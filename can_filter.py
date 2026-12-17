
from typing import Iterable, Iterator, Optional, Set, Tuple, Union

from can_frame import CanFrame


CANIdentifier = Tuple[int, Optional[bool]]
CANIdentifierInput = Union[int, Tuple[int, bool]]


class CANFilter:
    """
    Filters CAN frames using CAN IDs.

    Supports:
    - Integer IDs: match standard or extended frames.
    - (CAN ID, False): standard frames only.
    - (CAN ID, True): extended frames only.

    Original frames are never modified.
    """

    def __init__(
        self,
        allowed_ids: Optional[Iterable[CANIdentifierInput]] = None,
        blocked_ids: Optional[Iterable[CANIdentifierInput]] = None,
    ):
        self.allowed_ids = self._validate_ids(
            allowed_ids, "allowed_ids"
        )

        self.blocked_ids = self._validate_ids(
            blocked_ids, "blocked_ids"
        )

        if self.allowed_ids is not None:
            for allowed in self.allowed_ids:
                for blocked in self.blocked_ids:
                    if self._selectors_overlap(allowed, blocked):
                        raise ValueError(
                            "A CAN identifier cannot be both allowed "
                            "and blocked"
                        )

    @staticmethod
    def _normalize_identifier(value) -> CANIdentifier:
        if isinstance(value, bool):
            raise TypeError("CAN ID must not be a Boolean")

        if isinstance(value, int):
            can_id = value
            extended = None

        elif isinstance(value, tuple) and len(value) == 2:
            can_id, extended = value

            if isinstance(can_id, bool) or not isinstance(can_id, int):
                raise TypeError("CAN ID must be an integer")

            if not isinstance(extended, bool):
                raise TypeError(
                    "Extended ID flag must be Boolean"
                )
        else:
            raise TypeError(
                "Use an integer ID or (CAN ID, extended flag)"
            )

        if not 0 <= can_id <= 0x1FFFFFFF:
            raise ValueError(f"Invalid CAN ID: {can_id}")

        if extended is False and can_id > 0x7FF:
            raise ValueError(
                "Standard CAN ID cannot exceed 11 bits"
            )

        return can_id, extended

    @classmethod
    def _validate_ids(cls, ids, parameter_name):
        if ids is None:
            return None if parameter_name == "allowed_ids" else set()

        try:
            return {
                cls._normalize_identifier(value)
                for value in ids
            }
        except TypeError as exc:
            raise TypeError(
                f"{parameter_name} must be an iterable of valid CAN IDs"
            ) from exc

    @staticmethod
    def _selectors_overlap(first, second):
        first_id, first_extended = first
        second_id, second_extended = second

        return (
            first_id == second_id
            and (
                first_extended is None
                or second_extended is None
                or first_extended == second_extended
            )
        )

    def accept(self, frame: CanFrame) -> bool:
        if not isinstance(frame, CanFrame):
            raise TypeError("frame must be a CanFrame instance")

        identifier = (
            frame.arbitration_id,
            frame.is_extended_id,
        )

        if (
            identifier in self.blocked_ids
            or (identifier[0], None) in self.blocked_ids
        ):
            return False

        if self.allowed_ids is not None:
            return (
                identifier in self.allowed_ids
                or (identifier[0], None) in self.allowed_ids
            )

        return True

    def filter_frames(
        self,
        frames: Iterable[CanFrame],
    ) -> Iterator[CanFrame]:
        for frame in frames:
            if self.accept(frame):
                yield frame
