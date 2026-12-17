
import time
import threading
import can

from live_can_reader import LiveCANReader
from can_pipeline import CANPipeline


def run_test():

    print("\nELYNDRA - LIVE CAN PIPELINE INTEGRATION TEST")
    print("=" * 55)

    channel = "elyndra_integration_test"

    sender = can.Bus(
        interface="virtual",
        channel=channel
    )

    reader = LiveCANReader(
        interface="virtual",
        channel=channel,
        buffer_size=1000
    )

    pipeline = CANPipeline(
        log_path=None,
        message_rules={
            0x350: {"timeout_seconds": 0.5}
        },
        watchdog_interval_seconds=0.05
    )

    def send_test_frames():

        for i in range(10):

            message = can.Message(
                arbitration_id=0x350,
                data=bytes([i, 1, 2, 3, 4, 5, 6, 7]),
                is_extended_id=False
            )

            sender.send(message)
            time.sleep(0.02)

        # Allow the receiver to collect the frames.
        time.sleep(0.2)

        # End the live session.
        reader.close()

    try:

        reader.connect()

        print("Virtual CAN connection: PASSED")

        sender_thread = threading.Thread(
            target=send_test_frames
        )

        sender_thread.start()

        records = list(
            pipeline.process_frames(
                reader.read_frames()
            )
        )

        sender_thread.join()

        print("Pipeline processing: COMPLETED")

        print("Processed frames:", len(records))

        assert len(records) == 10, (
            f"Expected 10 frames, received {len(records)}"
        )

        print("Frame acquisition and processing: PASSED")

        stats = reader.get_statistics()

        print("Received frames:", stats["received_frames"])
        print("Dropped frames:", stats["dropped_frames"])

        assert stats["received_frames"] == 10
        assert stats["dropped_frames"] == 0

        print("Reader statistics: PASSED")

        assert (
            pipeline.watchdog_thread is None
            or not pipeline.watchdog_thread.is_alive()
        )

        print("Watchdog shutdown: PASSED")

        print("\nALL LIVE CAN INTEGRATION TESTS PASSED!")

    finally:

        reader.close()
        sender.shutdown()
        pipeline.stop_watchdog_monitoring()


if __name__ == "__main__":
    run_test()
