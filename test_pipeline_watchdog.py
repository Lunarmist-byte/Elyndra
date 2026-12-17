
from can_frame import CanFrame
from can_pipeline import CANPipeline


def run_test():

    print("\nELYNDRA - PIPELINE WATCHDOG INTEGRATION TEST")
    print("=" * 60)

    rules = {
        0x350: {"timeout_seconds": 1.0},
        0x351: {"timeout_seconds": 2.0}
    }

    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None,
        message_rules=rules
    )

    # Test 1: Watchdog is enabled
    assert pipeline.message_watchdog is not None

    print("Watchdog initialization: PASSED")

    # Test 2: Process an expected CAN message
    frame = CanFrame(
        timestamp=1000.0,
        arbitration_id=0x350,
        data=bytes.fromhex("01 02 03 04 05 06 07 08"),
        source="test"
    )

    records = list(pipeline.process_frames([frame]))

    assert len(records) == 1

    watchdog_data = records[0]["watchdog_data"]

    assert watchdog_data is not None
    assert watchdog_data["statuses"][0x350] == "received"
    assert watchdog_data["statuses"][0x351] == "never_received"

    print("Pipeline CAN message tracking: PASSED")

    # Test 3: Periodic timeout detection
    result = pipeline.check_message_watchdog(1002.0)

    assert any(
        warning["type"] == "can_message_timeout"
        and warning["can_id"] == 0x350
        for warning in result["warnings"]
    )

    assert any(
        warning["type"] == "missing_can_message"
        and warning["can_id"] == 0x351
        for warning in result["warnings"]
    )

    print("Pipeline message timeout detection: PASSED")

    # Test 4: Message recovery
    recovery_frame = CanFrame(
        timestamp=1002.1,
        arbitration_id=0x350,
        data=bytes.fromhex("08 07 06 05 04 03 02 01"),
        source="test"
    )

    recovery_records = list(
        pipeline.process_frames([recovery_frame])
    )

    assert len(recovery_records) == 1

    assert (
        recovery_records[0]["watchdog_data"]["statuses"][0x350]
        == "received"
    )

    print("Pipeline message recovery: PASSED")

    # Test 5: Watchdog disabled compatibility
    normal_pipeline = CANPipeline(
        dbc_path=None,
        log_path=None
    )

    assert normal_pipeline.message_watchdog is None

    normal_records = list(
        normal_pipeline.process_frames([frame])
    )

    assert len(normal_records) == 1
    assert normal_records[0]["watchdog_data"] is None

    print("Watchdog-disabled compatibility: PASSED")

    # Test 6: Pipeline counters
    assert pipeline.processed_count == 2

    print("Pipeline processing counters: PASSED")

    print("\nALL PIPELINE WATCHDOG TESTS PASSED!")


if __name__ == "__main__":
    run_test()
