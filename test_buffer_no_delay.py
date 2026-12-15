
import can
import threading
import time

from live_can_reader import LiveCANReader
from can_pipeline import CANPipeline


CHANNEL = "elyndra_no_delay_test"

TOTAL_FRAMES = 20000
BUFFER_SIZE = 10000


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

    print("ELYNDRA - CONTINUOUS CAN TEST (NO ARTIFICIAL DELAY)")
    print("=" * 60)

    reader = LiveCANReader(
        interface="virtual",
        channel=CHANNEL,
        buffer_size=BUFFER_SIZE,
    )

    reader.connect()

    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None,
    )

    sender_thread = threading.Thread(
        target=generate_traffic
    )

    processed = 0
    start_time = time.perf_counter()

    sender_thread.start()

    try:

        for record in pipeline.process_frames(
            reader.read_frames()
        ):

            processed += 1

            if processed % 5000 == 0:
                print("Frames processed:", processed)

            # No artificial processing delay.

            if processed >= TOTAL_FRAMES:
                break

        sender_thread.join()

    finally:

        reader.close()

        if sender_thread.is_alive():
            sender_thread.join()

    elapsed = time.perf_counter() - start_time

    stats = reader.get_statistics()

    print("\nTEST RESULTS")
    print("-" * 60)

    print("Frames generated:", TOTAL_FRAMES)
    print("Frames received:", stats["received_frames"])
    print("Frames processed:", processed)
    print("Frames dropped:", stats["dropped_frames"])
    print("Conversion errors:", stats["conversion_errors"])
    print("Remaining buffer:", stats["buffer_size"])
    print("Buffer capacity:", stats["buffer_capacity"])

    print("Processing time:", round(elapsed, 3), "seconds")

    if elapsed > 0:
        print(
            "Processing throughput:",
            round(processed / elapsed, 2),
            "frames/second"
        )

    print("\nVALIDATION")
    print("-" * 60)

    if stats["received_frames"] == (
        processed + stats["dropped_frames"]
    ):
        print("Frame accounting: PASSED")
    else:
        print("Frame accounting: FAILED")

    if stats["dropped_frames"] == 0:
        print("Frame loss: ZERO")
    else:
        print("Frame loss detected:", stats["dropped_frames"])

    if stats["conversion_errors"] == 0:
        print("Frame conversion: PASSED")
    else:
        print("Frame conversion: FAILED")

    print("\nNO-DELAY CAN TEST COMPLETED!")


if __name__ == "__main__":
    main()
