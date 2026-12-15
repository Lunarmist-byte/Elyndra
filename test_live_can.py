
import can
import threading
import time
import csv
from collections import Counter

from live_can_reader import LiveCANReader
from can_pipeline import CANPipeline

CHANNEL = "elyndra_test"
TOTAL_FRAMES = 1000

CAN_IDS = [0x350, 0x2C0, 0x180, 0x420]

LOG_PATH = "logs/live_pipeline_test.csv"


def generate_traffic():

    with can.Bus(
        interface="virtual",
        channel=CHANNEL,
        receive_own_messages=False,
    ) as sender:

        for i in range(TOTAL_FRAMES):

            can_id = CAN_IDS[i % len(CAN_IDS)]

            message = can.Message(
                arbitration_id=can_id,
                data=[
                    i % 256, 20, 30, 40,
                    50, 60, 70, 80
                ],
                is_extended_id=False,
            )

            sender.send(message)
            time.sleep(0.001)


def main():

    print("ELYNDRA - LIVE CAN BUFFERED LOGGING TEST")
    print("=" * 55)

    reader = LiveCANReader(
        interface="virtual",
        channel=CHANNEL,
        buffer_size=10000,
    )

    reader.connect()

    pipeline = CANPipeline(
        dbc_path=None,
        log_path=LOG_PATH,
    )

    sender_thread = threading.Thread(
        target=generate_traffic
    )

    sender_thread.start()

    iterator = pipeline.process_frames(
        reader.read_frames()
    )

    received = 0
    start_time = time.perf_counter()

    try:

        for record in iterator:

            received += 1

            if received % 100 == 0:
                print(f"Processed: {received}")

            if received >= TOTAL_FRAMES:
                break

    finally:

        iterator.close()
        reader.close()
        sender_thread.join()

    elapsed = time.perf_counter() - start_time

    print("\nPIPELINE RESULTS")
    print("-" * 55)
    print("Expected frames:", TOTAL_FRAMES)
    print("Frames processed:", received)
    print("Processing time:", round(elapsed, 3), "seconds")
    print("Log file:", LOG_PATH)

    # Buffer statistics

    buffer_stats = reader.get_statistics()

    print("\nBUFFER STATISTICS")
    print("-" * 55)
    print("Frames received by reader:", buffer_stats["received_frames"])
    print("Frames dropped:", buffer_stats["dropped_frames"])
    print("Conversion errors:", buffer_stats["conversion_errors"])
    print("Frames remaining in buffer:", buffer_stats["buffer_size"])
    print("Buffer capacity:", buffer_stats["buffer_capacity"])

    # Verify saved CSV file

    saved_count = 0
    saved_ids = Counter()

    with open(LOG_PATH, "r", newline="") as file:

        csv_reader = csv.DictReader(file)

        for row in csv_reader:
            saved_count += 1
            saved_ids[row["can_id"]] += 1

    print("\nLOG VERIFICATION")
    print("-" * 55)
    print("Expected frames:", TOTAL_FRAMES)
    print("Saved frames:", saved_count)
    print("Saved CAN IDs:", dict(saved_ids))

    if (
        received == TOTAL_FRAMES
        and saved_count == TOTAL_FRAMES
        and len(saved_ids) == len(CAN_IDS)
        and buffer_stats["dropped_frames"] == 0
        and buffer_stats["conversion_errors"] == 0
    ):
        print("\nBUFFERED LIVE CAN TEST PASSED!")

    else:
        print("\nBUFFERED LIVE CAN TEST FAILED!")


if __name__ == "__main__":
    main()
