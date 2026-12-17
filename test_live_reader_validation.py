
from live_can_reader import LiveCANReader


def run_test():
    print("\nELYNDRA - LIVE READER VALIDATION TEST")
    print("=" * 50)

    invalid_sizes = [True, 0, -1, 1.5]

    for size in invalid_sizes:
        try:
            LiveCANReader(
                interface="virtual",
                channel="validation",
                buffer_size=size
            )
            print(f"{size!r}: FAILED - Invalid size accepted")

        except (TypeError, ValueError):
            print(f"{size!r}: PASSED - Invalid size rejected")

    valid_reader = LiveCANReader(
        interface="virtual",
        channel="validation",
        buffer_size=100
    )

    assert valid_reader.buffer.maxsize == 100

    print("Valid buffer size: PASSED")
    print("\nALL VALIDATION TESTS COMPLETED!")


if __name__ == "__main__":
    run_test()
