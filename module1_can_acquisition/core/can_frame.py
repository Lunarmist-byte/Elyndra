
from dataclasses import dataclass
from typing import Optional
import math


@dataclass
class CanFrame:
    """
    Standard representation of a Classic CAN frame.

    Independent of dataset format and CAN hardware.
    Supports standard (11-bit) and extended (29-bit) CAN IDs.
    """

    timestamp: float
    arbitration_id: int
    data: bytes
    is_extended_id: bool = False
    dlc: Optional[int] = None
    source: str = "unknown"
    label: str = "unknown"

    def __post_init__(self):

        # Validate timestamp
        if isinstance(self.timestamp, bool) or not isinstance(
            self.timestamp, (int, float)
        ):
            raise TypeError("Timestamp must be a numeric value")

        if not math.isfinite(self.timestamp):
            raise ValueError("Timestamp must be finite")

        if self.timestamp < 0:
            raise ValueError("Timestamp cannot be negative")

        # Validate CAN ID
        if isinstance(self.arbitration_id, bool) or not isinstance(
            self.arbitration_id, int
        ):
            raise TypeError("CAN ID must be an integer")

        # Validate extended ID flag
        if not isinstance(self.is_extended_id, bool):
            raise TypeError("is_extended_id must be a Boolean")

        if self.is_extended_id:
            if not 0 <= self.arbitration_id <= 0x1FFFFFFF:
                raise ValueError("Invalid extended CAN ID")
        else:
            if not 0 <= self.arbitration_id <= 0x7FF:
                raise ValueError("Invalid standard CAN ID")

        # Validate payload
        if not isinstance(self.data, bytes):
            raise TypeError("CAN data must be bytes")

        if len(self.data) > 8:
            raise ValueError(
                "Classic CAN payload cannot exceed 8 bytes"
            )

        # Validate DLC
        if self.dlc is None:
            self.dlc = len(self.data)

        if isinstance(self.dlc, bool) or not isinstance(self.dlc, int):
            raise TypeError("DLC must be an integer")

        if not 0 <= self.dlc <= 8:
            raise ValueError("Classic CAN DLC must be between 0 and 8")

        if self.dlc != len(self.data):
            raise ValueError("DLC does not match payload length")

        # Validate metadata
        if not isinstance(self.source, str):
            raise TypeError("Source must be a string")

        if not isinstance(self.label, str):
            raise TypeError("Label must be a string")

    def to_dict(self):
        """Convert the frame into a standard dictionary."""

        return {
            "timestamp": self.timestamp,
            "can_id": self.arbitration_id,
            "can_id_hex": hex(self.arbitration_id),
            "is_extended_id": self.is_extended_id,
            "dlc": self.dlc,
            "data": self.data.hex(" "),
            "source": self.source,
            "label": self.label
        }
