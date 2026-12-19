
import csv
import math
import re
from pathlib import Path
from typing import Iterator, Optional

from can_frame import CanFrame
from can_reader import CANReader


class CSVReader(CANReader):
    """
    General-purpose CSV reader for CAN datasets.

    Supports:
    - Combined hexadecimal payload columns
    - Separate byte columns (Byte0, Byte1, ...)
    - Decimal and hexadecimal CAN IDs
    - Configurable timestamp units
    - Optional DLC, extended-ID and label columns
    - Parsing quality statistics
    """

    def __init__(
        self,
        file_path: str,
        timestamp_column: str = "timestamp",
        can_id_column: str = "can_id",
        data_column: Optional[str] = "data",
        dlc_column: Optional[str] = "dlc",
        delimiter: str = ",",
        timestamp_unit: str = "seconds",
        extended_id_column: Optional[str] = None,
        label_column: Optional[str] = None,
        byte_columns: Optional[list] = None,
    ):
        self.file_path = Path(file_path)
        self.timestamp_column = timestamp_column
        self.can_id_column = can_id_column
        self.data_column = data_column
        self.dlc_column = dlc_column
        self.delimiter = delimiter
        self.timestamp_unit = timestamp_unit
        self.extended_id_column = extended_id_column
        self.label_column = label_column
        self.byte_columns = byte_columns

        if not self.file_path.is_file():
            raise FileNotFoundError(
                f"CSV dataset not found: {self.file_path}"
            )

        if timestamp_unit not in {
            "seconds", "milliseconds", "microseconds"
        }:
            raise ValueError("Unsupported timestamp unit")

        if not data_column and not byte_columns:
            raise ValueError(
                "Specify a payload column or byte columns"
            )

        self.total_rows = 0
        self.parsed_rows = 0
        self.skipped_rows = 0
        self.skip_reasons = {}

    @staticmethod
    def parse_can_id(value: str):
        value = value.strip()

        if value.lower().startswith("0x"):
            can_id = int(value, 16)
        else:
            can_id = int(value, 10)

        return can_id

    @staticmethod
    def parse_boolean(value: str) -> bool:
        value = str(value).strip().lower()

        if value in {"true", "1", "yes", "extended"}:
            return True

        if value in {"false", "0", "no", "standard"}:
            return False

        raise ValueError("Invalid extended-ID flag")

    @staticmethod
    def parse_payload(value: str) -> bytes:
        """
        Parse common hexadecimal CAN payload representations.

        Accepted examples:
        - "05 28 84 66"
        - "05,28,84,66"
        - "05:28:84:66"
        - "05-28-84-66"
        - "0x05 0x28 0x84 0x66"
        - "05288466" (compact, two hex characters per byte)
        - "0x05288466"

        The payload is still validated as Classic CAN (0-8 bytes)
        by the reader and CanFrame.
        """
        value = str(value).strip()

        if not value:
            return b""

        normalized = re.sub(r"[,;:\\-]", " ", value)
        parts = normalized.split()
        byte_values = []

        for part in parts:
            token = part.strip()

            if token.lower().startswith("0x"):
                token = token[2:]

            if not token:
                raise ValueError("Empty hexadecimal payload token")

            if len(token) > 2:
                if len(token) % 2:
                    raise ValueError(
                        "Compact hexadecimal payload must contain "
                        "an even number of characters"
                    )

                byte_values.extend(
                    int(token[index:index + 2], 16)
                    for index in range(0, len(token), 2)
                )
            else:
                byte_values.append(int(token, 16))

        return bytes(byte_values)

    def _parse_byte_columns(self, row):
        values = []

        for column in self.byte_columns:
            value = row[column].strip()

            if not value:
                break

            if value.lower().startswith("0x"):
                values.append(int(value, 16))
            else:
                values.append(int(value, 16))

        return bytes(values)

    def get_quality_report(self):
        return {
            "file": self.file_path.name,
            "total_rows": self.total_rows,
            "parsed_rows": self.parsed_rows,
            "skipped_rows": self.skipped_rows,
            "skip_reasons": dict(self.skip_reasons),
        }

    def read_frames(self) -> Iterator[CanFrame]:

        self.total_rows = 0
        self.parsed_rows = 0
        self.skipped_rows = 0
        self.skip_reasons = {}

        with self.file_path.open(
            "r", newline="", encoding="utf-8-sig"
        ) as file:

            reader = csv.DictReader(
                file, delimiter=self.delimiter
            )

            if reader.fieldnames is None:
                raise ValueError("CSV file has no header")

            required = {
                self.timestamp_column,
                self.can_id_column,
            }

            if self.data_column:
                required.add(self.data_column)

            if self.byte_columns:
                required.update(self.byte_columns)

            if self.dlc_column:
                if self.dlc_column in reader.fieldnames:
                    pass

            if self.extended_id_column:
                required.add(self.extended_id_column)

            if self.label_column:
                required.add(self.label_column)

            missing = required - set(reader.fieldnames)

            if missing:
                raise ValueError(
                    f"Missing CSV columns: {sorted(missing)}"
                )

            for row in reader:
                self.total_rows += 1

                try:
                    timestamp = float(
                        row[self.timestamp_column]
                    )

                    if not math.isfinite(timestamp) or timestamp < 0:
                        raise ValueError("Invalid timestamp")

                    if self.timestamp_unit == "milliseconds":
                        timestamp /= 1000

                    elif self.timestamp_unit == "microseconds":
                        timestamp /= 1000000

                    can_id = self.parse_can_id(
                        row[self.can_id_column]
                    )

                    if self.byte_columns:
                        data = self._parse_byte_columns(row)
                    else:
                        data = self.parse_payload(
                            row[self.data_column]
                        )

                    if len(data) > 8:
                        raise ValueError(
                            "Classic CAN payload exceeds 8 bytes"
                        )

                    dlc_value = (
                        row.get(self.dlc_column)
                        if self.dlc_column else None
                    )

                    dlc = (
                        int(dlc_value)
                        if dlc_value and dlc_value.strip()
                        else len(data)
                    )

                    if dlc != len(data):
                        raise ValueError("DLC mismatch")

                    if self.extended_id_column:
                        is_extended = self.parse_boolean(
                            row[self.extended_id_column]
                        )
                    else:
                        is_extended = can_id > 0x7FF

                    label = "unknown"

                    if self.label_column:
                        label = (
                            row[self.label_column].strip()
                            or "unknown"
                        )

                    frame = CanFrame(
                        timestamp=timestamp,
                        arbitration_id=can_id,
                        data=data,
                        is_extended_id=is_extended,
                        dlc=dlc,
                        source=f"CSV:{self.file_path.name}",
                        label=label,
                    )

                    self.parsed_rows += 1
                    yield frame

                except (ValueError, TypeError, KeyError) as error:
                    self.skipped_rows += 1

                    reason = str(error) or type(error).__name__

                    self.skip_reasons[reason] = (
                        self.skip_reasons.get(reason, 0) + 1
                    )
