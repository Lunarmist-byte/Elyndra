
import math
from threading import Thread, Event, Lock, current_thread
from time import perf_counter, monotonic
from typing import Iterable, Optional

from can_frame import CanFrame
from can_filter import CANFilter
from can_validator import CANValidator
from can_statistics import CANStatistics
from can_decoder import CANDecoder
from can_logger import CANLogger
from signal_standardizer import SignalStandardizer
from signal_quality_monitor import SignalQualityMonitor
from can_message_watchdog import CANMessageWatchdog


class CANPipeline:
    """
    Generalized CAN processing pipeline.

    Flow:
    Reader -> Filter -> Validator -> Statistics
           -> Message Watchdog -> Decoder
           -> Signal Standardizer
           -> Signal Quality Monitor
           -> Logger -> Output

    Supports optional automatic background watchdog monitoring.
    """

    def __init__(
        self,
        dbc_path: Optional[str] = None,
        log_path: Optional[str] = "logs/pipeline_output.csv",
        allowed_ids=None,
        blocked_ids=None,
        signal_rules=None,
        duplicate_window_seconds=0.001,
        message_rules=None,
        watchdog_interval_seconds=0.1,
    ):

        if (
            not isinstance(watchdog_interval_seconds, (int, float))
            or isinstance(watchdog_interval_seconds, bool)
            or not math.isfinite(watchdog_interval_seconds)
            or watchdog_interval_seconds <= 0
        ):
            raise ValueError(
                "Watchdog interval must be a positive finite number"
            )

        self.can_filter = CANFilter(
            allowed_ids=allowed_ids,
            blocked_ids=blocked_ids,
        )

        self.validator = CANValidator()
        self.statistics = CANStatistics()
        self.decoder = CANDecoder(dbc_path)
        self.signal_standardizer = SignalStandardizer()

        self.signal_quality_monitor = SignalQualityMonitor(
            signal_rules=signal_rules,
            duplicate_window_seconds=duplicate_window_seconds,
        )

        self.message_watchdog = (
            CANMessageWatchdog(message_rules)
            if message_rules is not None
            else None
        )

        self.logger = (
            CANLogger(log_path)
            if log_path is not None
            else None
        )

        self.active_ecu_profile = None

        self.processed_count = 0
        self.decoded_count = 0
        self.unknown_count = 0

        self.total_processing_time_ms = 0.0
        self.max_processing_time_ms = 0.0
        self.latency_samples = 0

        # Background watchdog configuration
        self.watchdog_interval_seconds = watchdog_interval_seconds

        self.watchdog_stop_event = Event()
        self.watchdog_thread = None
        self.watchdog_lock = Lock()

        # Map source timestamps to the monotonic system clock.
        self._watchdog_source_timestamp = None
        self._watchdog_monotonic_timestamp = None

        self.latest_watchdog_result = None

    def configure_ecu_profile(self, config_manager, profile_id):
        """
        Select an ECU profile and configure its DBC decoder.
        """

        profile = config_manager.select_profile(profile_id)

        config_manager.configure_decoder(self.decoder)

        self.active_ecu_profile = profile

        return {
            "profile_id": profile["profile_id"],
            "profile_name": profile["profile_name"],
            "dbc_file": profile["dbc_file"],
            "bitrate": profile["can_settings"]["bitrate"],
        }

    def _update_watchdog_clock(self, frame_timestamp):
        """
        Associate the latest source timestamp with the
        computer's monotonic clock.
        """

        if (
            self._watchdog_source_timestamp is None
            or frame_timestamp >= self._watchdog_source_timestamp
        ):
            self._watchdog_source_timestamp = frame_timestamp
            self._watchdog_monotonic_timestamp = monotonic()

    def _get_watchdog_current_timestamp(self):
        """
        Calculate the current timestamp in the same time
        domain as the incoming CAN frames.
        """

        if self._watchdog_source_timestamp is None:
            return None

        elapsed = (
            monotonic() - self._watchdog_monotonic_timestamp
        )

        return self._watchdog_source_timestamp + elapsed

    def _watchdog_loop(self):
        """
        Periodically check expected CAN message intervals,
        including while the CAN bus is idle.
        """

        while not self.watchdog_stop_event.wait(
            self.watchdog_interval_seconds
        ):

            try:
                with self.watchdog_lock:

                    current_timestamp = (
                        self._get_watchdog_current_timestamp()
                    )

                    # Wait until the first frame establishes
                    # the source timestamp time base.
                    if current_timestamp is None:
                        continue

                    self.latest_watchdog_result = (
                        self.message_watchdog.check(
                            current_timestamp
                        )
                    )

            except Exception as error:
                with self.watchdog_lock:
                    self.latest_watchdog_result = {
                        "healthy": False,
                        "error": str(error),
                    }

    def start_watchdog_monitoring(self):
        """
        Start automatic background watchdog monitoring.
        """

        if self.message_watchdog is None:
            return False

        if (
            self.watchdog_thread is not None
            and self.watchdog_thread.is_alive()
        ):
            return True

        self.watchdog_stop_event.clear()

        self.watchdog_thread = Thread(
            target=self._watchdog_loop,
            name="Elyndra-CAN-Watchdog",
            daemon=True,
        )

        self.watchdog_thread.start()

        return True

    def stop_watchdog_monitoring(self):
        """
        Stop the background watchdog safely.
        """

        self.watchdog_stop_event.set()

        thread = self.watchdog_thread

        if thread is not None and thread is not current_thread():
            thread.join(timeout=2.0)

            if not thread.is_alive():
                self.watchdog_thread = None

    def check_message_watchdog(self, current_timestamp):
        """
        Manually check expected CAN message intervals.
        """

        if self.message_watchdog is None:
            return None

        with self.watchdog_lock:

            result = self.message_watchdog.check(
                current_timestamp
            )

            self.latest_watchdog_result = result

            return result

    def get_latest_watchdog_status(self):
        """
        Return the latest automatic watchdog result.
        """

        with self.watchdog_lock:
            return self.latest_watchdog_result

    def process_frames(self, frames: Iterable[CanFrame]):
        """
        Process, decode, standardize and monitor CAN frames.
        """

        if self.logger is not None:
            self.logger.open()

        if self.message_watchdog is not None:
            self.start_watchdog_monitoring()

        try:

            for frame in self.can_filter.filter_frames(frames):

                start_time = perf_counter()

                validation = self.validator.validate(frame)

                if not validation["valid"]:
                    continue

                self.statistics.update(frame)

                # 1. Message-level monitoring
                watchdog_data = None

                if self.message_watchdog is not None:

                    with self.watchdog_lock:

                        self.message_watchdog.record_frame(frame)

                        self._update_watchdog_clock(
                            frame.timestamp
                        )

                        watchdog_data = (
                            self.message_watchdog.check(
                                frame.timestamp
                            )
                        )

                        self.latest_watchdog_result = watchdog_data

                # 2. Decode CAN frame
                decoded = self.decoder.decode(frame)

                # 3. Standardize decoded signals
                standardized = None
                quality = None

                if self.active_ecu_profile is not None:

                    standardized = (
                        self.signal_standardizer.standardize(
                            decoded,
                            self.active_ecu_profile,
                        )
                    )

                    # 4. Signal-level quality monitoring
                    quality = self.signal_quality_monitor.check(
                        standardized
                    )

                processing_time_ms = (
                    perf_counter() - start_time
                ) * 1000

                self.total_processing_time_ms += processing_time_ms

                self.max_processing_time_ms = max(
                    self.max_processing_time_ms,
                    processing_time_ms,
                )

                self.latency_samples += 1

                record = {
                    "frame": frame.to_dict(),
                    "label": frame.label,
                    "validation": validation,
                    "decoded_data": decoded,
                    "standardized_data": standardized,
                    "quality_data": quality,
                    "watchdog_data": watchdog_data,
                }

                self.processed_count += 1

                if decoded["decoded"]:
                    self.decoded_count += 1
                else:
                    self.unknown_count += 1

                if self.logger is not None:
                    self.logger.write_frame(frame)

                yield record

        finally:

            self.stop_watchdog_monitoring()

            if self.logger is not None:
                self.logger.close()
