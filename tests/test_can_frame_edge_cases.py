
from can_frame import CanFrame

def run_test():
    print("\nELYNDRA - CAN FRAME EDGE CASE TEST")
    print("=" * 50)

    tests = [
        ("NaN timestamp", {"timestamp": float("nan")}),
        ("Infinite timestamp", {"timestamp": float("inf")}),
        ("Boolean CAN ID", {"arbitration_id": True}),
        ("Invalid DLC type", {"dlc": 1.5}),
        ("Invalid extended flag", {"is_extended_id": 1}),
    ]

    for name, changes in tests:
        arguments = {
            "timestamp": 1.0,
            "arbitration_id": 100,
            "data": b"\x01"
        }
        arguments.update(changes)

        try:
            CanFrame(**arguments)
            print(name + ": FAILED - Invalid value accepted")
        except (ValueError, TypeError):
            print(name + ": PASSED - Invalid value rejected")

    print("\nALL EDGE CASE TESTS COMPLETED!")


if __name__ == "__main__":
    run_test()
