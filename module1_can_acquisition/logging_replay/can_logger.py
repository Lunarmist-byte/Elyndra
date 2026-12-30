
import csv
from pathlib import Path
from typing import Iterable

from can_frame import CanFrame


class CANLogger:
    """
    Saves CAN frames to CSV efficiently.
    Keeps the file open during streaming.
    """

    COLUMNS = [
        "timestamp",
        "can_id",
        "is_extended_id",
        "dlc",
        "data",
        "source",
        "label"
    ]

    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

        self.file = None
        self.writer = None

    def open(self):
        if self.file is not None:
            return

        self.file = self.file_path.open(
            "w", newline="", encoding="utf-8"
        )

        self.writer = csv.DictWriter(
            self.file,
            fieldnames=self.COLUMNS
        )

        self.writer.writeheader()

    def write_frame(self, frame: CanFrame):
        if self.writer is None:
            raise RuntimeError("Logger is not open")

        self.writer.writerow({
            "timestamp": frame.timestamp,
            "can_id": hex(frame.arbitration_id),
            "is_extended_id": frame.is_extended_id,
            "dlc": frame.dlc,
            "data": frame.data.hex(" "),
            "source": frame.source,
            "label": frame.label,
        })

    def close(self):
        if self.file is not None:
            self.file.close()
            self.file = None
            self.writer = None

    def log_frames(self, frames: Iterable[CanFrame]) -> int:
        count = 0

        self.open()

        try:
            for frame in frames:
                self.write_frame(frame)
                count += 1
        finally:
            self.close()

        return count

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
