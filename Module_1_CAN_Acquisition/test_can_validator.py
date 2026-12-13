
from can_frame import CanFrame
from can_validator import CANValidator


def main():
    validator = CANValidator(duplicate_window=0.001)

    frames = [
        CanFrame(1.000, 0x350, bytes.fromhex("05 28 84 66 6d 00 00 a2")),
        CanFrame(1.010, 0x2C0, bytes.fromhex("14 00 00 00 00 00 00 00")),
        CanFrame(1.0105, 0x2C0, bytes.fromhex("14 00 00 00 00 00 00 00")),
        CanFrame(1.020, 0x430, bytes.fromhex("00 00 00 00 00 00 00 00")),
        CanFrame(1.005, 0x350, bytes.fromhex("05 28 84 66 6d 00 00 a2")),
    ]

    print("\nCAN Data Validation Test")
    print("-" * 45)

    for number, frame in enumerate(frames, start=1):
        result = validator.validate(frame)

        print(f"\nFrame {number}")
        print("CAN ID:", result["can_id"])
        print("Valid:", result["valid"])
        print("Issues:", result["issues"])

    print("\nValidation Summary")
    print("-" * 45)

    summary = validator.get_summary()

    for key, value in summary.items():
        print(f"{key}: {value}")

    assert summary["total_frames"] == 5
    assert summary["valid_frames"] == 3
    assert summary["invalid_frames"] == 2
    assert summary["duplicate_frames"] == 1
    assert summary["out_of_order_frames"] == 1

    print("\nCAN validator test PASSED!")


if __name__ == "__main__":
    main()
