
from typing import Iterable, Optional
from time import perf_counter

from can_frame import CanFrame
from can_filter import CANFilter
from can_validator import CANValidator
from can_statistics import CANStatistics
from can_decoder import CANDecoder
from can_logger import CANLogger


class CANPipeline:
    """
    CAN processing pipeline.

    Flow:
    Reader -> Filter -> Validator -> Statistics
           -> Decoder -> Logger -> Output
    """

    def __init__(
        self,
        dbc_path: Optional[str] = None,
        log_path: Optional[str] = "logs/pipeline_output.csv",
        allowed_ids=None,
        blocked_ids=None,
    ):
        self.can_filter = CANFilter(
            allowed_ids=allowed_ids,
            blocked_ids=blocked_ids,
        )

        self.validator = CANValidator()
        self.statistics = CANStatistics()
        self.decoder = CANDecoder(dbc_path)

        self.logger = (
            CANLogger(log_path)
            if log_path is not None
            else None
        )

        self.processed_count = 0
        self.decoded_count = 0
        self.unknown_count = 0

        self.total_processing_time_ms = 0.0
        self.max_processing_time_ms = 0.0
        self.latency_samples = 0

    def process_frames(self, frames: Iterable[CanFrame]):

        if self.logger is not None:
            self.logger.open()

        try:
            for frame in self.can_filter.filter_frames(frames):

                start_time = perf_counter()

                validation = self.validator.validate(frame)

                if not validation["valid"]:
                    continue

                self.statistics.update(frame)

                decoded = self.decoder.decode(frame)

                processing_time_ms = (
                    perf_counter() - start_time
                ) * 1000

                self.total_processing_time_ms += processing_time_ms
                self.max_processing_time_ms = max(
                    self.max_processing_time_ms,
                    processing_time_ms
                )
                self.latency_samples += 1

                record = {
                    "frame": frame.to_dict(),
                    "label": frame.label,
                    "validation": validation,
                    "decoded_data": decoded,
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
            if self.logger is not None:
                self.logger.close()

    def get_latency_summary(self):
        if self.latency_samples == 0:
            return {
                "samples": 0,
                "average_ms": 0,
                "maximum_ms": 0,
            }

        return {
            "samples": self.latency_samples,
            "average_ms": (
                self.total_processing_time_ms
                / self.latency_samples
            ),
            "maximum_ms": self.max_processing_time_ms,
        }

    def get_summary(self) -> dict:
        return {
            "processing": {
                "records_produced": self.processed_count,
                "decoded_frames": self.decoded_count,
                "unknown_frames": self.unknown_count,
            },
            "validation": self.validator.get_summary(),
            "statistics": self.statistics.get_summary(),
            "latency": self.get_latency_summary(),
        }
