
import csv
from pathlib import Path
from typing import Iterator

from can_frame import CanFrame
from can_reader import CANReader


class HCRLAttackReader(CANReader):
    """
    Reads HCRL attack CSV files with variable payload lengths.
    Supports Classic CAN frames with DLC from 0 to 8.
    """

    def __init__(self, file_path: str):
        self.file_path = Path(file_path)

        if not self.file_path.is_file():
            raise FileNotFoundError(
                f"Dataset not found: {self.file_path}"
            )

        self.total_rows = 0
        self.parsed_frames = 0
        self.skipped_rows = 0
        self.skip_reasons = {}
        self.label_counts = {}

    def read_frames(self) -> Iterator[CanFrame]:

        self.total_rows = 0
        self.parsed_frames = 0
        self.skipped_rows = 0
        self.skip_reasons = {}
        self.label_counts = {}

        with self.file_path.open(
            "r", newline="", encoding="utf-8-sig"
        ) as file:

            reader = csv.reader(file)

            for row in reader:
                self.total_rows += 1

                try:
                    if len(row) < 4:
                        self._record_skip("Too few columns")
                        continue

                    timestamp = float(row[0])
                    can_id = int(row[1], 16)
                    dlc = int(row[2])

                    if not 0 <= dlc <= 8:
                        self._record_skip("Invalid DLC")
                        continue

                    if len(row) != dlc + 4:
                        self._record_skip("Column count does not match DLC")
                        continue

                    data = bytes(
                        int(value, 16) for value in row[3:3 + dlc]
                    )

                    flag = row[-1].strip()

                    frame = CanFrame(
                        timestamp=timestamp,
                        arbitration_id=can_id,
                        data=data,
                        is_extended_id=can_id > 0x7FF,
                        dlc=dlc,
                        source="HCRL_ATTACK",
                        label=flag,
                    )

                    self.label_counts[flag] = (
                        self.label_counts.get(flag, 0) + 1
                    )

                    self.parsed_frames += 1
                    yield frame

                except (ValueError, TypeError, IndexError):
                    self._record_skip("Invalid CAN frame")

    def _record_skip(self, reason):
        self.skipped_rows += 1
        self.skip_reasons[reason] = (
            self.skip_reasons.get(reason, 0) + 1
        )

    def get_summary(self):
        return {
            "total_rows": self.total_rows,
            "parsed_frames": self.parsed_frames,
            "skipped_rows": self.skipped_rows,
            "skip_reasons": self.skip_reasons.copy(),
            "label_counts": self.label_counts.copy(),
        }
