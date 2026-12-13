
from typing import Iterable, Iterator, Optional, Set

from can_frame import CanFrame


class CANFilter:
    """
    Filters CAN frames using configurable CAN IDs.

    The original frames are not modified.
    """

    def __init__(
        self,
        allowed_ids: Optional[Iterable[int]] = None,
        blocked_ids: Optional[Iterable[int]] = None,
    ):
        self.allowed_ids: Optional[Set[int]] = (
            set(allowed_ids) if allowed_ids is not None else None
        )

        self.blocked_ids: Set[int] = (
            set(blocked_ids) if blocked_ids is not None else set()
        )

        if self.allowed_ids is not None and self.allowed_ids & self.blocked_ids:
            raise ValueError(
                "A CAN ID cannot be both allowed and blocked"
            )

    def accept(self, frame: CanFrame) -> bool:
        """
        Returns True if the frame passes the filter.
        """

        can_id = frame.arbitration_id

        if can_id in self.blocked_ids:
            return False

        if self.allowed_ids is not None:
            return can_id in self.allowed_ids

        return True

    def filter_frames(
        self,
        frames: Iterable[CanFrame],
    ) -> Iterator[CanFrame]:
        """
        Yields only frames that pass the filter.
        """

        for frame in frames:
            if self.accept(frame):
                yield frame
