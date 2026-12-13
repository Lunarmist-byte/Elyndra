
from dataclasses import dataclass
from typing import Optional


@dataclass
class CanFrame:
    """
    Standard representation of a CAN frame.
    Independent of dataset format or CAN hardware.
    """

    timestamp: float
    arbitration_id: int
    data: bytes
    is_extended_id: bool = False
    dlc: Optional[int] = None
    source: str = "unknown"
    label: str = "unknown"

    def __post_init__(self):

        if self.timestamp < 0:
            raise ValueError("Timestamp cannot be negative")

        if not isinstance(self.arbitration_id, int):
            raise TypeError("CAN ID must be an integer")

        if self.is_extended_id:
            if not 0 <= self.arbitration_id <= 0x1FFFFFFF:
                raise ValueError("Invalid extended CAN ID")
        else:
            if not 0 <= self.arbitration_id <= 0x7FF:
                raise ValueError("Invalid standard CAN ID")

        if not isinstance(self.data, bytes):
            raise TypeError("CAN data must be bytes")

        if len(self.data) > 8:
            raise ValueError("Classic CAN payload cannot exceed 8 bytes")

        if self.dlc is None:
            self.dlc = len(self.data)

        if self.dlc != len(self.data):
            raise ValueError("DLC does not match payload length")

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
