
import csv
from pathlib import Path
from typing import Iterator

from can_frame import CanFrame
from can_reader import CANReader


class CSVReader(CANReader):
    """
    Reads CAN frames from CSV files.

    Column names can be configured to support
    different CSV dataset formats.
    """

    def __init__(
        self,
        file_path: str,
        timestamp_column: str = "timestamp",
        can_id_column: str = "can_id",
        data_column: str = "data",
        dlc_column: str = "dlc",
        delimiter: str = ",",
        timestamp_unit: str = "seconds",
    ):
        self.file_path = Path(file_path)
        self.timestamp_column = timestamp_column
        self.can_id_column = can_id_column
        self.data_column = data_column
        self.dlc_column = dlc_column
        self.delimiter = delimiter
        self.timestamp_unit = timestamp_unit

        if not self.file_path.is_file():
            raise FileNotFoundError(
                f"CSV dataset not found: {self.file_path}"
            )

        if timestamp_unit not in {"seconds", "milliseconds", "microseconds"}:
            raise ValueError("Unsupported timestamp unit")

    @staticmethod
    def parse_can_id(value: str) -> tuple[int, bool]:
        value = value.strip()

        if value.lower().startswith("0x"):
            can_id = int(value, 16)
        else:
            can_id = int(value, 10)

        is_extended = can_id > 0x7FF

        return can_id, is_extended

    @staticmethod
    def parse_payload(value: str) -> bytes:
        value = value.strip()

        if not value:
            return b""

        # Supports: "05 28 84 66"
        # Also supports: "05,28,84,66" only if another delimiter
        # is configured for the CSV file itself.
        parts = value.replace(",", " ").split()

        return bytes(int(part, 16) for part in parts)

    def read_frames(self) -> Iterator[CanFrame]:

        with self.file_path.open(
            "r", newline="", encoding="utf-8-sig"
        ) as file:

            reader = csv.DictReader(
                file, delimiter=self.delimiter
            )

            required = {
                self.timestamp_column,
                self.can_id_column,
                self.data_column,
            }

            if reader.fieldnames is None or not required.issubset(
                set(reader.fieldnames)
            ):
                raise ValueError(
                    f"CSV must contain columns: {sorted(required)}"
                )

            for row in reader:
                try:
                    timestamp = float(
                        row[self.timestamp_column]
                    )

                    if self.timestamp_unit == "milliseconds":
                        timestamp /= 1_000

                    elif self.timestamp_unit == "microseconds":
                        timestamp /= 1_000_000

                    can_id, is_extended = self.parse_can_id(
                        row[self.can_id_column]
                    )

                    data = self.parse_payload(
                        row[self.data_column]
                    )

                    dlc_value = row.get(self.dlc_column)

                    dlc = (
                        int(dlc_value)
                        if dlc_value and dlc_value.strip()
                        else len(data)
                    )

                    yield CanFrame(
                        timestamp=timestamp,
                        arbitration_id=can_id,
                        data=data,
                        is_extended_id=is_extended,
                        dlc=dlc,
                        source=f"CSV:{self.file_path.name}",
                    )

                except (ValueError, TypeError, KeyError):
                    continue
