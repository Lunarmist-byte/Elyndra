
import time

from can_frame import CanFrame
from can_pipeline import CANPipeline


def run_test():

    print("\nELYNDRA - AUTOMATIC WATCHDOG TEST")
    print("=" * 55)

    rules = {
        0x350: {"timeout_seconds": 0.3}
    }

    pipeline = CANPipeline(
        log_path=None,
        message_rules=rules,
        watchdog_interval_seconds=0.05,
    )

    # Send one CAN frame first
    frame = CanFrame(
        timestamp=1000.0,
        arbitration_id=0x350,
        data=bytes.fromhex("01 02 03 04 05 06 07 08"),
        source="test"
    )

    records = list(pipeline.process_frames([frame]))

    assert len(records) == 1

    print("Initial CAN message reception: PASSED")

    # Start monitoring AFTER frame processing finishes
    assert pipeline.start_watchdog_monitoring()

    print("Background watchdog startup: PASSED")

    # Wait while no additional CAN frames arrive
    time.sleep(0.5)

    result = pipeline.get_latest_watchdog_status()

    assert result is not None

    assert any(
        warning["type"] == "can_message_timeout"
        and warning["can_id"] == 0x350
        for warning in result["warnings"]
    )

    print("Automatic timeout detection during idle: PASSED")

    # Stop monitoring
    pipeline.stop_watchdog_monitoring()

    assert (
        pipeline.watchdog_thread is None
        or not pipeline.watchdog_thread.is_alive()
    )

    print("Background watchdog shutdown: PASSED")

    print("\nALL AUTOMATIC WATCHDOG TESTS PASSED!")


if __name__ == "__main__":
    run_test()
