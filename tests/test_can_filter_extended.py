
from can_frame import CanFrame
from can_filter import CANFilter


def main():
    print("\nSTANDARD AND EXTENDED CAN FILTER TEST\n")

    # Create a standard CAN frame.
    standard_frame = CanFrame(
        timestamp=1.0,
        arbitration_id=0x350,
        data=b"\x01",
        is_extended_id=False,
    )

    # Create an extended CAN frame with the same numerical ID.
    extended_frame = CanFrame(
        timestamp=1.1,
        arbitration_id=0x350,
        data=b"\x02",
        is_extended_id=True,
    )

    frames = [standard_frame, extended_frame]

    # Accept only standard CAN ID 0x350.
    can_filter = CANFilter(
        allowed_ids=[(0x350, False)]
    )

    result = list(can_filter.filter_frames(frames))

    print("Input frames:", len(frames))
    print("Accepted frames:", len(result))

    for frame in result:
        print(
            f"ID={hex(frame.arbitration_id)}, "
            f"Extended={frame.is_extended_id}"
        )

    # Verify that only the standard frame is accepted.
    assert len(result) == 1
    assert result[0].arbitration_id == 0x350
    assert result[0].is_extended_id is False

    print("\nStandard/extended CAN filtering test PASSED!")


if __name__ == "__main__":
    main()
