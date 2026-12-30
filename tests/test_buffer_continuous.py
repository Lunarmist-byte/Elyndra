
import can
import threading
import time

from live_can_reader import LiveCANReader
from can_pipeline import CANPipeline


CHANNEL = "elyndra_continuous_test"

TOTAL_FRAMES = 20000
BUFFER_SIZE = 2000

# Artificial processing delay to simulate a slower consumer.
PROCESSING_DELAY = 0.0002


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


def stop_reader_after_sending(sender_thread, reader):

    sender_thread.join()

    # Allow the background receiver to collect pending frames.
    time.sleep(1)

    reader.stop_event.set()


def main():

    print("ELYNDRA - CONTINUOUS CAN PROCESSING TEST")
    print("=" * 55)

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

    monitor_thread = threading.Thread(
        target=stop_reader_after_sending,
        args=(sender_thread, reader),
    )

    processed = 0
    start_time = time.perf_counter()

    sender_thread.start()
    monitor_thread.start()

    try:

        for record in pipeline.process_frames(
            reader.read_frames()
        ):

            processed += 1

            # Simulate processing workload.
            time.sleep(PROCESSING_DELAY)

            if processed % 2000 == 0:
                print("Frames processed:", processed)

    finally:

        reader.close()
        sender_thread.join()
        monitor_thread.join()

    elapsed = time.perf_counter() - start_time

    stats = reader.get_statistics()

    print("\nCONTINUOUS PROCESSING RESULTS")
    print("-" * 55)

    print("Frames generated:", TOTAL_FRAMES)
    print("Frames received:", stats["received_frames"])
    print("Frames processed:", processed)
    print("Frames dropped:", stats["dropped_frames"])
    print("Conversion errors:", stats["conversion_errors"])
    print("Remaining buffer:", stats["buffer_size"])
    print("Buffer capacity:", stats["buffer_capacity"])
    print("Processing time:", round(elapsed, 3), "seconds")

    print("\nVALIDATION CHECKS")
    print("-" * 55)

    if stats["buffer_size"] <= BUFFER_SIZE:
        print("Buffer capacity: PASSED")
    else:
        print("Buffer capacity: FAILED")

    if stats["received_frames"] == (
        processed + stats["dropped_frames"]
    ):
        print("Frame accounting: PASSED")
    else:
        print("Frame accounting: CHECK REQUIRED")

    if stats["conversion_errors"] == 0:
        print("Frame conversion: PASSED")
    else:
        print("Frame conversion: FAILED")

    if stats["buffer_size"] == 0:
        print("Buffer draining: PASSED")
    else:
        print("Buffer draining: FAILED")

    print("\nCONTINUOUS CAN TEST COMPLETED!")


if __name__ == "__main__":
    main()
