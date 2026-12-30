
import math


class SignalQualityMonitor:
    """
    Monitors standardized CAN signal quality.

    Supports:
    - CAN-ID-specific signal expectations
    - Missing and stale signals
    - Configured value ranges
    - Duplicate CAN frame detection
    - Out-of-order timestamp detection
    - Invalid signal format and values
    """

    def __init__(
        self,
        signal_rules=None,
        duplicate_window_seconds=0.001
    ):

        self.signal_rules = signal_rules or {}

        self.duplicate_window_seconds = (
            duplicate_window_seconds
        )

        if (
            not isinstance(self.duplicate_window_seconds, (int, float))
            or isinstance(self.duplicate_window_seconds, bool)
            or not math.isfinite(self.duplicate_window_seconds)
            or self.duplicate_window_seconds < 0
        ):
            raise ValueError(
                "Duplicate window must be a non-negative finite number"
            )

        self.last_signal_timestamps = {}
        self.last_frame_by_id = {}
        self.last_timestamp = None

        self.total_checks = 0
        self.total_warnings = 0

    def check(self, standardized_data):

        if not isinstance(standardized_data, dict):
            raise TypeError(
                "Standardized data must be a dictionary"
            )

        timestamp = standardized_data.get("timestamp")

        if (
            not isinstance(timestamp, (int, float))
            or isinstance(timestamp, bool)
            or not math.isfinite(timestamp)
            or timestamp < 0
        ):
            raise ValueError("Invalid signal timestamp")

        signals = standardized_data.get("signals", {})

        if not isinstance(signals, dict):
            raise ValueError("Signals must be a dictionary")

        warnings = []
        signal_status = {}

        self.total_checks += 1

        # 1. Timestamp ordering
        if (
            self.last_timestamp is not None
            and timestamp < self.last_timestamp
        ):
            warnings.append({
                "type": "out_of_order_timestamp",
                "message": (
                    "Timestamp is older than the previous timestamp"
                )
            })

        if (
            self.last_timestamp is None
            or timestamp > self.last_timestamp
        ):
            self.last_timestamp = timestamp

        # 2. Duplicate frame detection
        can_id = standardized_data.get("can_id")
        raw_data = standardized_data.get("raw_data")

        if can_id is not None and raw_data is not None:

            previous = self.last_frame_by_id.get(can_id)

            if previous is not None:

                previous_timestamp, previous_data = previous

                time_difference = timestamp - previous_timestamp

                if (
                    raw_data == previous_data
                    and 0 <= time_difference
                    <= self.duplicate_window_seconds
                ):
                    warnings.append({
                        "type": "possible_duplicate_frame",
                        "message": (
                            "Identical CAN frame received "
                            "within duplicate window"
                        )
                    })

            if previous is None or timestamp >= previous[0]:
                self.last_frame_by_id[can_id] = (
                    timestamp,
                    raw_data
                )

        # 3. Validate configured signal rules
        if not isinstance(self.signal_rules, dict):
            raise ValueError(
                "Signal rules must be a dictionary"
            )

        for signal_name, rule in self.signal_rules.items():

            if not isinstance(rule, dict):
                raise ValueError(
                    f"Invalid rule configuration for {signal_name}"
                )

            expected_can_id = rule.get("can_id")

            # Skip missing/stale checks when another CAN ID arrives.
            # Rules without can_id retain the previous behavior.
            if (
                expected_can_id is not None
                and can_id != expected_can_id
            ):
                continue

            if signal_name not in signals:

                last_seen = self.last_signal_timestamps.get(
                    signal_name
                )

                stale_after = rule.get("stale_after_seconds")

                if last_seen is None:
                    warnings.append({
                        "type": "missing_signal",
                        "signal": signal_name,
                        "can_id": expected_can_id,
                        "message": (
                            "Expected signal has not been received"
                        )
                    })

                elif (
                    stale_after is not None
                    and timestamp >= last_seen
                    and timestamp - last_seen > stale_after
                ):
                    warnings.append({
                        "type": "stale_signal",
                        "signal": signal_name,
                        "can_id": expected_can_id,
                        "message": (
                            "Signal has not been updated "
                            "within the configured interval"
                        )
                    })

                continue

            signal = signals[signal_name]

            if (
                not isinstance(signal, dict)
                or "value" not in signal
            ):
                warnings.append({
                    "type": "invalid_signal_format",
                    "signal": signal_name,
                    "message": (
                        "Signal does not contain a valid value field"
                    )
                })
                continue

            value = signal["value"]

            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not math.isfinite(value)
            ):
                warnings.append({
                    "type": "invalid_signal_value",
                    "signal": signal_name,
                    "message": "Signal value is not a valid finite number"
                })
                continue

            self.last_signal_timestamps[signal_name] = timestamp

            minimum = rule.get("min_value")
            maximum = rule.get("max_value")

            if minimum is not None and value < minimum:
                warnings.append({
                    "type": "below_configured_range",
                    "signal": signal_name,
                    "value": value,
                    "limit": minimum
                })

            if maximum is not None and value > maximum:
                warnings.append({
                    "type": "above_configured_range",
                    "signal": signal_name,
                    "value": value,
                    "limit": maximum
                })

            signal_status[signal_name] = "received"

        self.total_warnings += len(warnings)

        return {
            "timestamp": timestamp,
            "quality_ok": len(warnings) == 0,
            "warnings": warnings,
            "signal_status": signal_status,
            "warning_count": len(warnings)
        }
