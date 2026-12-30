
from can_frame import CanFrame
from can_validator import CANValidator


def main():
    validator = CANValidator(duplicate_window=0.001)

    frames = [
        CanFrame(1.000, 0x350, bytes.fromhex("01 02 03 04")),
        CanFrame(1.0005, 0x350, bytes.fromhex("01 02 03 04")),
        CanFrame(0.900, 0x2C0, bytes.fromhex("05 06 07 08")),
    ]

    print("\nELYNDRA - CAN VALIDATOR WARNING TEST")
    print("=" * 45)

    for number, frame in enumerate(frames, start=1):
        result = validator.validate(frame)

        print(f"\nFrame {number}")
        print("Valid:", result["valid"])
        print("Issues:", result["issues"])
        print("Warnings:", result["warnings"])

    print("\nFINAL SUMMARY")
    print(validator.get_summary())

    summary = validator.get_summary()

    assert summary["valid_frames"] == 3
    assert summary["invalid_frames"] == 0
    assert summary["duplicate_frames"] == 1
    assert summary["out_of_order_frames"] == 1

    print("\nVALIDATOR WARNING TEST PASSED!")


if __name__ == "__main__":
    main()
