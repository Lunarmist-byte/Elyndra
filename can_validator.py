
from collections import Counter
from math import isfinite
from typing import Optional

from can_frame import CanFrame


class CANValidator:
    """
    Validates CAN frame structure and reports data-quality warnings.

    Duplicate and out-of-order frames are warnings,
    not automatic reasons to discard a frame.
    """

    def __init__(self, duplicate_window: float = 0.001):
        if duplicate_window < 0 or not isfinite(duplicate_window):
            raise ValueError("Duplicate window must be finite and non-negative")

        self.duplicate_window = duplicate_window
        self.previous_frame: Optional[CanFrame] = None
        self.latest_timestamp: Optional[float] = None

        self.total_frames = 0
        self.valid_frames = 0
        self.invalid_frames = 0
        self.duplicate_frames = 0
        self.out_of_order_frames = 0

        self.errors = Counter()
        self.warnings = Counter()

    def validate(self, frame: CanFrame) -> dict:
        self.total_frames += 1

        issues = []
        warnings = []

        # Check timestamp
        if not isinstance(frame.timestamp, (int, float)):
            issues.append("Invalid timestamp")
        elif not isfinite(frame.timestamp) or frame.timestamp < 0:
            issues.append("Invalid timestamp")

        # Check CAN identifier
        maximum_id = (
            0x1FFFFFFF if frame.is_extended_id else 0x7FF
        )

        if not isinstance(frame.arbitration_id, int):
            issues.append("Invalid CAN ID")
        elif not 0 <= frame.arbitration_id <= maximum_id:
            issues.append("Invalid CAN ID")

        # Check payload
        if not isinstance(frame.data, bytes):
            issues.append("Invalid CAN payload")
        elif len(frame.data) > 8:
            issues.append("Payload exceeds Classic CAN limit")

        if isinstance(frame.data, bytes):
            if frame.dlc != len(frame.data):
                issues.append("DLC does not match payload length")

        # Check timestamp order
        timestamp_valid = (
            isinstance(frame.timestamp, (int, float))
            and isfinite(frame.timestamp)
            and frame.timestamp >= 0
        )

        if timestamp_valid and self.latest_timestamp is not None:
            if frame.timestamp < self.latest_timestamp:
                warnings.append("Out-of-order timestamp")
                self.out_of_order_frames += 1

        # Check consecutive repeated frames
        if (
            timestamp_valid
            and self.previous_frame is not None
            and frame.data == self.previous_frame.data
            and frame.arbitration_id == self.previous_frame.arbitration_id
            and frame.is_extended_id == self.previous_frame.is_extended_id
        ):
            time_difference = abs(
                frame.timestamp - self.previous_frame.timestamp
            )

            if time_difference <= self.duplicate_window:
                warnings.append("Possible duplicate frame")
                self.duplicate_frames += 1

        # Update timestamp tracking
        if timestamp_valid:
            if self.latest_timestamp is None:
                self.latest_timestamp = frame.timestamp
            else:
                self.latest_timestamp = max(
                    self.latest_timestamp, frame.timestamp
                )

        self.previous_frame = frame

        # Record errors and warnings separately
        for issue in issues:
            self.errors[issue] += 1

        for warning in warnings:
            self.warnings[warning] += 1

        is_valid = len(issues) == 0

        if is_valid:
            self.valid_frames += 1
        else:
            self.invalid_frames += 1

        return {
            "valid": is_valid,
            "issues": issues,
            "warnings": warnings,
            "can_id": hex(frame.arbitration_id),
            "timestamp": frame.timestamp,
        }

    def get_summary(self) -> dict:
        return {
            "total_frames": self.total_frames,
            "valid_frames": self.valid_frames,
            "invalid_frames": self.invalid_frames,
            "duplicate_frames": self.duplicate_frames,
            "out_of_order_frames": self.out_of_order_frames,
            "error_counts": dict(self.errors),
            "warning_counts": dict(self.warnings),
        }
