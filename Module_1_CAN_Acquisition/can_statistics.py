
from collections import Counter
from typing import Iterable

from can_frame import CanFrame


class CANStatistics:
    """
    Calculates basic statistics from CAN traffic.
    """

    def __init__(self):
        self.total_frames = 0
        self.id_counts = Counter()
        self.first_timestamp = None
        self.last_timestamp = None

    def update(self, frame: CanFrame):
        """
        Updates statistics using one CAN frame.
        """

        self.total_frames += 1

        self.id_counts[frame.arbitration_id] += 1

        if self.first_timestamp is None:
            self.first_timestamp = frame.timestamp

        self.last_timestamp = frame.timestamp

    def process(self, frames: Iterable[CanFrame]):
        """
        Processes multiple CAN frames.
        """

        for frame in frames:
            self.update(frame)

        return self.get_summary()

    def get_summary(self) -> dict:
        """
        Returns the calculated statistics.
        """

        duration = 0.0

        if (
            self.first_timestamp is not None
            and self.last_timestamp is not None
        ):
            duration = max(
                0.0,
                self.last_timestamp - self.first_timestamp
            )

        frames_per_second = (
            self.total_frames / duration
            if duration > 0
            else 0.0
        )

        return {
            "total_frames": self.total_frames,
            "unique_can_ids": len(self.id_counts),
            "first_timestamp": self.first_timestamp,
            "last_timestamp": self.last_timestamp,
            "duration_seconds": duration,
            "average_frames_per_second": frames_per_second,
            "frames_per_can_id": {
                hex(can_id): count
                for can_id, count in self.id_counts.items()
            },
        }
