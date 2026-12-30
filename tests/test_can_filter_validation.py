
from can_frame import CanFrame
from can_filter import CANFilter


def expect_error(description, function):
    try:
        function()
    except (ValueError, TypeError):
        print(f"PASS: {description}")
        return

    raise AssertionError(f"FAIL: {description} was accepted")


def main():
    print("\nCAN FILTER VALIDATION TESTS\n")

    frames = [
        CanFrame(1.0, 0x350, b"\x01"),
        CanFrame(1.1, 0x2C0, b"\x02"),
        CanFrame(1.2, 0x430, b"\x03"),
    ]

    # 1. Block selected IDs.
    blocked = CANFilter(blocked_ids=[0x2C0])
    result = list(blocked.filter_frames(frames))

    assert [f.arbitration_id for f in result] == [0x350, 0x430]
    print("PASS: Blocked IDs are rejected")

    # 2. Allow and block together.
    combined = CANFilter(
        allowed_ids=[0x350, 0x2C0],
        blocked_ids=[0x430],
    )

    result = list(combined.filter_frames(frames))

    assert [f.arbitration_id for f in result] == [0x350, 0x2C0]
    print("PASS: Allow and block filters work together")

    # 3. Conflicting IDs.
    expect_error(
        "Conflicting allowed and blocked IDs",
        lambda: CANFilter(
            allowed_ids=[0x350],
            blocked_ids=[0x350],
        ),
    )

    # 4. Invalid CAN IDs.
    for invalid_id in [-1, 0x20000000, True, 1.5, "848"]:
        expect_error(
            f"Invalid CAN ID {invalid_id!r}",
            lambda value=invalid_id: CANFilter(allowed_ids=[value]),
        )

    # 5. Invalid frame input.
    can_filter = CANFilter()

    expect_error(
        "Non-CanFrame input",
        lambda: can_filter.accept("not a CAN frame"),
    )

    # 6. Original frames remain unchanged.
    original = [frame.to_dict() for frame in frames]

    list(CANFilter(allowed_ids=[0x350]).filter_frames(frames))

    assert [frame.to_dict() for frame in frames] == original
    print("PASS: Original frames remain unchanged")

    print("\nAll CAN filter validation tests PASSED!")


if __name__ == "__main__":
    main()
