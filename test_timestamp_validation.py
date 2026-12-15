
from can_frame import CanFrame
from can_validator import CANValidator


def create_frame(timestamp, can_id=0x350, data=None, dlc=None):

    if data is None:
        data = bytes([0x05, 0x28, 0x84, 0x66, 0x6D, 0, 0, 0xA2])

    return CanFrame(
        timestamp=timestamp,
        arbitration_id=can_id,
        data=data,
        dlc=dlc,
        source="TIMESTAMP_TEST",
    )


def main():

    print("ELYNDRA - TIMESTAMP AND DATA QUALITY TEST")
    print("=" * 60)

    validator = CANValidator()

    test_cases = [
        ("Chronological frame 1", 1000.0, 0x350),
        ("Chronological frame 2", 1000.1, 0x2C0),
        ("Duplicate frame", 1000.1005, 0x2C0),
        ("Out-of-order frame", 999.5, 0x180),
        ("New chronological frame", 1000.5, 0x420),
    ]

    print("\nVALID FRAME TESTS")
    print("-" * 60)

    for name, timestamp, can_id in test_cases:

        frame = create_frame(
            timestamp=timestamp,
            can_id=can_id,
        )

        result = validator.validate(frame)

        print("\nTest:", name)
        print("Timestamp:", timestamp)
        print("CAN ID:", hex(can_id))
        print("Validation result:", result)

    print("\nINVALID FRAME TESTS")
    print("-" * 60)

    invalid_cases = [
        (
            "Negative timestamp",
            lambda: create_frame(-1.0),
        ),
        (
            "Payload exceeds 8 bytes",
            lambda: create_frame(
                1001.0,
                data=bytes(range(9)),
            ),
        ),
        (
            "DLC does not match payload",
            lambda: create_frame(
                1002.0,
                data=bytes([1, 2, 3, 4]),
                dlc=8,
            ),
        ),
        (
            "Invalid standard CAN ID",
            lambda: create_frame(
                1003.0,
                can_id=0x800,
            ),
        ),
    ]

    for name, create_invalid in invalid_cases:

        try:
            frame = create_invalid()
            result = validator.validate(frame)

            print("\nTest:", name)
            print("Frame created successfully.")
            print("Validation result:", result)

        except (ValueError, TypeError) as error:

            print("\nTest:", name)
            print("Invalid frame rejected:", error)

    print("\nTIMESTAMP AND DATA QUALITY TEST COMPLETED!")


if __name__ == "__main__":
    main()
