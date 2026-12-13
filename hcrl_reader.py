
import re
from pathlib import Path
from typing import Iterator

from can_frame import CanFrame
from can_reader import CANReader


class HCRLReader(CANReader):
    """
    Reads HCRL CAN text logs.
    Tracks successfully parsed and skipped lines.
    """

    LINE_PATTERN = re.compile(
        r"Timestamp:\s*([\d.]+)\s+"
        r"ID:\s*([0-9A-Fa-f]+)\s+"
        r"[0-9]+\s+"
        r"DLC:\s*(\d+)\s+"
        r"((?:[0-9A-Fa-f]{2}\s*)*)"
    )

    def __init__(self, file_path: str):
        self.file_path = Path(file_path)

        if not self.file_path.is_file():
            raise FileNotFoundError(
                f"CAN dataset not found: {self.file_path}"
            )

        self.total_lines = 0
        self.parsed_frames = 0
        self.skipped_lines = 0
        self.skip_reasons = {}

    def read_frames(self) -> Iterator[CanFrame]:

        # Reset counters whenever reading starts.
        self.total_lines = 0
        self.parsed_frames = 0
        self.skipped_lines = 0
        self.skip_reasons = {}

        with self.file_path.open(
            "r", encoding="utf-8", errors="replace"
        ) as file:

            for line in file:
                self.total_lines += 1

                match = self.LINE_PATTERN.search(line)

                if not match:
                    self._record_skip("Invalid line format")
                    continue

                try:
                    timestamp = float(match.group(1))
                    can_id = int(match.group(2), 16)
                    dlc = int(match.group(3))

                    payload_text = match.group(4).split()

                    data = bytes(
                        int(byte, 16) for byte in payload_text
                    )

                    if dlc != len(data):
                        self._record_skip("DLC mismatch")
                        continue

                    frame = CanFrame(
                        timestamp=timestamp,
                        arbitration_id=can_id,
                        data=data,
                        is_extended_id=can_id > 0x7FF,
                        dlc=dlc,
                        source="HCRL"
                    )

                    self.parsed_frames += 1
                    yield frame

                except (ValueError, TypeError):
                    self._record_skip("Invalid CAN frame")

    def _record_skip(self, reason):
        self.skipped_lines += 1
        self.skip_reasons[reason] = (
            self.skip_reasons.get(reason, 0) + 1
        )

    def get_summary(self):
        return {
            "total_lines": self.total_lines,
            "parsed_frames": self.parsed_frames,
            "skipped_lines": self.skipped_lines,
            "skip_reasons": self.skip_reasons.copy(),
        }
