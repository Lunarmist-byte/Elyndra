
import time
import threading
import can

from live_can_reader import LiveCANReader
from can_pipeline import CANPipeline


def run_test():

    print("\nELYNDRA - LIVE WATCHDOG TIMEOUT AND RECOVERY TEST")
    print("=" * 60)

    channel = "elyndra_watchdog_recovery"

    can_id = 0x350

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
            can_id: {"timeout_seconds": 0.4}
        },
        watchdog_interval_seconds=0.05
    )

    observed_statuses = set()
    processing_finished = threading.Event()

    def observe_watchdog():

        while not processing_finished.is_set():

            result = pipeline.get_latest_watchdog_status()

            if result is not None:

                status = result.get(
                    "statuses", {}
                ).get(can_id)

                if status is not None:
                    observed_statuses.add(status)

            time.sleep(0.01)

    def send_test_frames():

        # Phase 1: Normal CAN communication
        print("\nPhase 1: Sending normal CAN messages")

        for i in range(3):

            sender.send(
                can.Message(
                    arbitration_id=can_id,
                    data=bytes([i, 1, 2, 3, 4, 5, 6, 7]),
                    is_extended_id=False
                )
            )

            time.sleep(0.05)

        # Phase 2: Stop CAN communication
        print("Phase 2: Stopping CAN messages")

        time.sleep(0.8)

        # Phase 3: Resume CAN communication
        print("Phase 3: Resuming CAN messages")

        for i in range(3, 6):

            sender.send(
                can.Message(
                    arbitration_id=can_id,
                    data=bytes([i, 1, 2, 3, 4, 5, 6, 7]),
                    is_extended_id=False
                )
            )

            time.sleep(0.05)

        time.sleep(0.2)

        reader.close()

    try:

        reader.connect()

        observer_thread = threading.Thread(
            target=observe_watchdog
        )

        observer_thread.start()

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

        processing_finished.set()
        observer_thread.join()

        print("\n--- TEST RESULTS ---")

        print("Processed frames:", len(records))
        print("Observed watchdog states:", observed_statuses)

        assert len(records) == 6, (
            f"Expected 6 frames, received {len(records)}"
        )

        assert "received" in observed_statuses, (
            "Normal message reception was not observed"
        )

        assert "timeout" in observed_statuses, (
            "Watchdog did not detect the missing message"
        )

        assert "received" in observed_statuses, (
            "Watchdog did not recover after messages resumed"
        )

        print("Normal message reception: PASSED")
        print("Automatic timeout detection: PASSED")
        print("Message recovery: PASSED")

        print("\nALL WATCHDOG RECOVERY TESTS PASSED!")

    finally:

        processing_finished.set()
        reader.close()
        sender.shutdown()
        pipeline.stop_watchdog_monitoring()


if __name__ == "__main__":
    run_test()
