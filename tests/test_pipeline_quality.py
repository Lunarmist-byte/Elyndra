
from can_pipeline import CANPipeline
from ecu_config_manager import ECUConfigManager
from can_frame import CanFrame


def run_test():

    print("\nELYNDRA - PIPELINE QUALITY INTEGRATION TEST")
    print("=" * 60)

    manager = ECUConfigManager()

    signal_rules = {
        "engine_speed": {
            "min_value": 0,
            "max_value": 8000,
            "stale_after_seconds": 1.0
        },
        "vehicle_speed": {
            "min_value": 0,
            "max_value": 300,
            "stale_after_seconds": 1.0
        }
    }

    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None,
        signal_rules=signal_rules
    )

    # Test 1: Configure ECU A
    pipeline.configure_ecu_profile(
        manager,
        "ELYNDRA_DEFAULT_001"
    )

    frame_a = CanFrame(
        timestamp=1000.0,
        arbitration_id=0x350,
        data=bytes.fromhex("05 28 84 66 6d 00 00 a2")
    )

    results_a = list(pipeline.process_frames([frame_a]))

    assert len(results_a) == 1

    record_a = results_a[0]

    assert record_a["decoded_data"]["decoded"] is True
    assert record_a["standardized_data"] is not None
    assert record_a["quality_data"] is not None

    assert record_a["quality_data"]["quality_ok"] is True

    print("ECU A quality integration: PASSED")

    # Test 2: Verify quality warnings
    frame_b = CanFrame(
        timestamp=1000.1,
        arbitration_id=0x350,
        data=bytes.fromhex("05 28 84 66 6d 00 00 a2")
    )

    # Both expected signals are received again.
    result_b = list(pipeline.process_frames([frame_b]))

    assert result_b[0]["quality_data"]["quality_ok"] is True

    print("Valid repeated signal processing: PASSED")

    # Test 3: Verify all output fields
    required_fields = [
        "frame",
        "label",
        "validation",
        "decoded_data",
        "standardized_data",
        "quality_data"
    ]

    for field in required_fields:
        assert field in record_a

    print("Complete pipeline output: PASSED")

    # Test 4: Switch to ECU B
    pipeline.configure_ecu_profile(
        manager,
        "ELYNDRA_VEHICLE_B"
    )

    frame_c = CanFrame(
        timestamp=1000.2,
        arbitration_id=512,
        data=bytes.fromhex("10 27 5A 00 00 00 00 00")
    )

    results_c = list(pipeline.process_frames([frame_c]))

    signals_c = results_c[0]["standardized_data"]["signals"]

    assert "battery_voltage" in signals_c
    assert "engine_temperature" in signals_c

    assert results_c[0]["quality_data"] is not None

    print("ECU B quality integration: PASSED")

    # Test 5: Pipeline counters
    assert pipeline.processed_count == 3
    assert pipeline.decoded_count == 3
    assert pipeline.unknown_count == 0

    print("Pipeline counters: PASSED")

    print("\nALL PIPELINE QUALITY INTEGRATION TESTS PASSED!")


if __name__ == "__main__":
    run_test()
