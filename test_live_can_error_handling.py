
from live_can_reader import LiveCANReader


def run_test():

    print("\nELYNDRA - CAN CONNECTION ERROR TEST")
    print("=" * 55)

    # Deliberately use an unsupported CAN interface.
    reader = LiveCANReader(
        interface="elyndra_invalid_interface",
        channel="invalid_channel",
        buffer_size=100
    )

    connection_failed = False

    try:
        reader.connect()

    except Exception as error:
        connection_failed = True
        print("Connection failure detected:", type(error).__name__)

    assert connection_failed, (
        "Expected the unsupported interface to cause a connection error"
    )

    print("Unsupported interface detection: PASSED")

    # Verify that no receiver was started.
    assert reader.bus is None
    assert reader.receiver_thread is None

    print("No invalid connection retained: PASSED")

    # Verify reader statistics remain safe.
    stats = reader.get_statistics()

    assert stats["received_frames"] == 0
    assert stats["dropped_frames"] == 0
    assert stats["conversion_errors"] == 0

    print("Reader state after connection failure: PASSED")

    reader.close()

    print("Safe cleanup after connection failure: PASSED")

    print("\nALL CONNECTION ERROR TESTS PASSED!")


if __name__ == "__main__":
    run_test()
