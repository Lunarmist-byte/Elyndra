
from abc import ABC, abstractmethod
from typing import Iterator

from can_frame import CanFrame


class CANReader(ABC):
    """
    Base class for all CAN data readers.

    Every input source must provide CAN frames
    in the common CanFrame format.
    """

    @abstractmethod
    def read_frames(self) -> Iterator[CanFrame]:
        """
        Read CAN frames one by one.
        """
        pass
