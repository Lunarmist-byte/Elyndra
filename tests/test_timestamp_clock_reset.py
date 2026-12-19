
from can_frame import CanFrame
from can_validator import CANValidator


def create_frame(timestamp, data):
    return CanFrame(
        timestamp=timestamp,
        arbitration_id=0x123,
        data=bytes(data),
        is_extended_id=False,
        dlc=len(data),
        source="TIMESTAMP_TEST"
    )


def run_test():

    print("\nELYNDRA - TIMESTAMP AND CLOCK RESET TEST")
    print("=" * 55)

    validator = CANValidator(duplicate_window=0.001)

    test_cases = [
        ("Normal timestamp", 1.0, [1, 2, 3, 4]),
        ("Increasing timestamp", 2.0, [5, 6, 7, 8]),
        ("Duplicate frame", 2.0005, [5, 6, 7, 8]),
        ("Out-of-order timestamp", 1.5, [9, 10, 11, 12]),
        ("Clock reset timestamp", 0.0, [13, 14, 15, 16]),
    ]

    for name, timestamp, data in test_cases:

        result = validator.validate(
            create_frame(timestamp, data)
        )

        print(f"\n{name}")
        print("Valid:", result["valid"])
        print("Issues:", result["issues"])
        print("Warnings:", result["warnings"])

    print("\n--- VALIDATOR SUMMARY ---")

    summary = validator.get_summary()

    for key, value in summary.items():
        print(f"{key}: {value}")

    assert summary["total_frames"] == 5
    assert summary["valid_frames"] == 5
    assert summary["invalid_frames"] == 0
    assert summary["duplicate_frames"] == 1
    assert summary["out_of_order_frames"] == 2

    print("\nALL TIMESTAMP VALIDATION TESTS PASSED!")


if __name__ == "__main__":
    run_test()
