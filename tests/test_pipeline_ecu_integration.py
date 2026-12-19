
from can_pipeline import CANPipeline
from ecu_config_manager import ECUConfigManager
from can_frame import CanFrame


def run_test():

    print("\nELYNDRA - PIPELINE ECU INTEGRATION TEST")
    print("=" * 55)

    manager = ECUConfigManager()

    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None
    )

    # Test 1: Configure ECU A
    config_a = pipeline.configure_ecu_profile(
        manager,
        "ELYNDRA_DEFAULT_001"
    )

    assert config_a["profile_id"] == "ELYNDRA_DEFAULT_001"

    frame_a = CanFrame(
        timestamp=1000.0,
        arbitration_id=0x350,
        data=bytes.fromhex("05 28 84 66 6d 00 00 a2"),
    )

    results_a = list(pipeline.process_frames([frame_a]))

    assert len(results_a) == 1
    assert results_a[0]["decoded_data"]["decoded"] is True
    assert "EngineSpeed" in results_a[0]["decoded_data"]["signals"]

    print("Pipeline with ECU A: PASSED")

    # Test 2: Switch to ECU B
    config_b = pipeline.configure_ecu_profile(
        manager,
        "ELYNDRA_VEHICLE_B"
    )

    assert config_b["profile_id"] == "ELYNDRA_VEHICLE_B"

    frame_b = CanFrame(
        timestamp=1000.1,
        arbitration_id=512,
        data=bytes.fromhex("10 27 5A 00 00 00 00 00"),
    )

    results_b = list(pipeline.process_frames([frame_b]))

    assert len(results_b) == 1
    assert results_b[0]["decoded_data"]["decoded"] is True

    signals = results_b[0]["decoded_data"]["signals"]

    assert signals["BatteryVoltage"] == 100.0
    assert signals["EngineTemperature"] == 50

    print("Pipeline with ECU B: PASSED")

    # Test 3: Old ECU definitions must no longer decode
    old_results = list(pipeline.process_frames([frame_a]))

    assert len(old_results) == 1
    assert old_results[0]["decoded_data"]["decoded"] is False

    print("Pipeline DBC switching: PASSED")

    # Test 4: Verify Member 2 handoff fields
    record = results_b[0]

    assert "frame" in record
    assert "label" in record
    assert "validation" in record
    assert "decoded_data" in record

    print("Member 2 handoff compatibility: PASSED")

    # Test 5: Verify pipeline counters
    assert pipeline.processed_count == 3
    assert pipeline.decoded_count == 2
    assert pipeline.unknown_count == 1

    print("Pipeline statistics: PASSED")

    print("\nALL PIPELINE ECU INTEGRATION TESTS PASSED!")


if __name__ == "__main__":
    run_test()
