
from can_frame import CanFrame
from can_filter import CANFilter


def main():

    # Create sample CAN frames.
    frames = [
        CanFrame(1.0, 0x350, bytes.fromhex("05 28 84 66 6d 00 00 a2")),
        CanFrame(1.1, 0x2C0, bytes.fromhex("14 00 00 00 00 00 00 00")),
        CanFrame(1.2, 0x430, bytes.fromhex("00 00 00 00 00 00 00 00")),
        CanFrame(1.3, 0x4B1, bytes.fromhex("00 00 00 00 00 00 00 00")),
    ]

    # Allow only selected CAN IDs.
    can_filter = CANFilter(
        allowed_ids=[0x350, 0x2C0]
    )

    filtered_frames = list(
        can_filter.filter_frames(frames)
    )

    print("\nOriginal CAN frames:", len(frames))
    print("Filtered CAN frames:", len(filtered_frames))

    print("\nAccepted frames:\n")

    for frame in filtered_frames:
        print(frame.to_dict())

    # Verify the result.
    assert len(filtered_frames) == 2
    assert all(
        frame.arbitration_id in [0x350, 0x2C0]
        for frame in filtered_frames
    )

    print("\nCAN filtering test PASSED!")


if __name__ == "__main__":
    main()
