
from can_frame import CanFrame


def run_test():

    print("\nELYNDRA - INVALID CAN FRAME TEST")
    print("=" * 55)

    passed = 0

    test_cases = [
        (
            "Negative timestamp",
            {
                "timestamp": -1.0,
                "arbitration_id": 0x350,
                "data": b"\x01\x02"
            }
        ),
        (
            "Invalid standard CAN ID",
            {
                "timestamp": 1.0,
                "arbitration_id": 0x800,
                "data": b"\x01\x02"
            }
        ),
        (
            "Payload exceeding 8 bytes",
            {
                "timestamp": 1.0,
                "arbitration_id": 0x350,
                "data": b"\x01\x02\x03\x04\x05\x06\x07\x08\x09"
            }
        ),
        (
            "DLC and payload mismatch",
            {
                "timestamp": 1.0,
                "arbitration_id": 0x350,
                "data": b"\x01\x02",
                "dlc": 8
            }
        ),
        (
            "Invalid extended CAN ID",
            {
                "timestamp": 1.0,
                "arbitration_id": 0x20000000,
                "data": b"\x01",
                "is_extended_id": True
            }
        )
    ]

    for name, arguments in test_cases:

        try:
            CanFrame(**arguments)

        except (ValueError, TypeError):
            print(f"{name}: PASSED")
            passed += 1

        else:
            raise AssertionError(
                f"{name} was not rejected"
            )

    # Verify that a valid frame is still accepted.
    valid_frame = CanFrame(
        timestamp=1.0,
        arbitration_id=0x350,
        data=b"\x01\x02\x03\x04"
    )

    assert valid_frame.dlc == 4

    print("Valid CAN frame acceptance: PASSED")

    print(f"\nInvalid cases passed: {passed}/{len(test_cases)}")

    print("\nALL INVALID CAN FRAME TESTS PASSED!")


if __name__ == "__main__":
    run_test()
