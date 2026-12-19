
import can
import threading
import time

from live_can_reader import LiveCANReader


CHANNEL = "elyndra_stress_test"

TOTAL_FRAMES = 50000
BUFFER_SIZE = 1000


def generate_traffic():

    with can.Bus(
        interface="virtual",
        channel=CHANNEL,
        receive_own_messages=False,
    ) as sender:

        for i in range(TOTAL_FRAMES):

            message = can.Message(
                arbitration_id=0x350 + (i % 4),
                data=[
                    i % 256,
                    20, 30, 40,
                    50, 60, 70, 80
                ],
                is_extended_id=False,
            )

            sender.send(message)


def main():

    print("ELYNDRA - CAN BUFFER STRESS TEST")
    print("=" * 55)

    reader = LiveCANReader(
        interface="virtual",
        channel=CHANNEL,
        buffer_size=BUFFER_SIZE,
    )

    reader.connect()

    sender_thread = threading.Thread(
        target=generate_traffic
    )

    start_time = time.perf_counter()

    sender_thread.start()

    # Allow traffic to arrive while the buffer is not consumed.
    sender_thread.join()

    # Give the receiver thread a short opportunity to collect
    # any frames still waiting in the virtual CAN interface.
    time.sleep(0.5)

    stats = reader.get_statistics()

    print("\nSTRESS TEST RESULTS")
    print("-" * 55)
    print("Frames generated:", TOTAL_FRAMES)
    print("Frames received by reader:", stats["received_frames"])
    print("Frames dropped:", stats["dropped_frames"])
    print("Conversion errors:", stats["conversion_errors"])
    print("Frames waiting in buffer:", stats["buffer_size"])
    print("Buffer capacity:", stats["buffer_capacity"])
    print(
        "Test duration:",
        round(time.perf_counter() - start_time, 3),
        "seconds"
    )

    # Drain the buffer before closing.
    drained = 0

    for _ in range(BUFFER_SIZE):

        try:
            reader.buffer.get_nowait()
            drained += 1

        except Exception:
            break

    reader.close()

    print("\nBUFFER DRAIN RESULTS")
    print("-" * 55)
    print("Frames drained:", drained)

    print("\nTEST CHECKS")
    print("-" * 55)

    if stats["buffer_size"] <= BUFFER_SIZE:
        print("Buffer capacity check: PASSED")
    else:
        print("Buffer capacity check: FAILED")

    if stats["dropped_frames"] > 0:
        print("Overflow detection: PASSED")
        print("The buffer correctly counted dropped frames.")
    else:
        print(
            "Overflow detection: NOT TRIGGERED "
            "(no overflow occurred in this run)."
        )

    if stats["conversion_errors"] == 0:
        print("Frame conversion check: PASSED")
    else:
        print("Frame conversion check: FAILED")

    print("\nCAN BUFFER STRESS TEST COMPLETED!")


if __name__ == "__main__":
    main()
