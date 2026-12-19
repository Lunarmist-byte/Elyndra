
import time
from queue import Empty

import can

from live_can_reader import LiveCANReader


def run_test():

    print("\nELYNDRA - LIVE CAN BUFFER OVERFLOW TEST")
    print("=" * 55)

    channel = "elyndra_buffer_overflow"

    sender = can.Bus(
        interface="virtual",
        channel=channel
    )

    reader = LiveCANReader(
        interface="virtual",
        channel=channel,
        buffer_size=100
    )

    try:
        reader.connect()

        print("Virtual CAN connection: PASSED")

        total_sent = 5000

        for i in range(total_sent):
            message = can.Message(
                arbitration_id=0x350,
                data=bytes([
                    i % 256,
                    1, 2, 3, 4, 5, 6, 7
                ]),
                is_extended_id=False
            )

            sender.send(message)

        time.sleep(1)

        # Stop reception before checking and draining the queue.
        reader.close()

        stats = reader.get_statistics()

        print("\n--- BUFFER RESULTS ---")
        print("Frames sent:", total_sent)
        print("Frames received:", stats["received_frames"])
        print("Frames dropped:", stats["dropped_frames"])
        print("Frames buffered:", stats["buffer_size"])
        print("Buffer capacity:", stats["buffer_capacity"])

        assert stats["received_frames"] == total_sent
        assert stats["received_frames"] == (
            stats["dropped_frames"] + stats["buffer_size"]
        )

        assert stats["buffer_size"] <= stats["buffer_capacity"]

        print("\nBuffer capacity validation: PASSED")
        print("Dropped-frame accounting: PASSED")

        # Drain the queue without using the blocking iterator.
        drained_frames = []

        while True:
            try:
                frame = reader.buffer.get_nowait()
                drained_frames.append(frame)
            except Empty:
                break

        print("Frames retrieved:", len(drained_frames))

        assert len(drained_frames) == stats["buffer_size"]

        print("Buffer draining: PASSED")

        print("\nALL BUFFER OVERFLOW TESTS PASSED!")

    finally:
        reader.close()
        sender.shutdown()


if __name__ == "__main__":
    run_test()
