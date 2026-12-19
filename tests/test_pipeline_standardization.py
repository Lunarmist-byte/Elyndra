
from can_pipeline import CANPipeline
from ecu_config_manager import ECUConfigManager
from can_frame import CanFrame


def run_test():

    print("\nELYNDRA - PIPELINE STANDARDIZATION TEST")
    print("=" * 55)

    manager = ECUConfigManager()

    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None
    )

    # Test 1: ECU A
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

    signals_a = record_a["standardized_data"]["signals"]

    assert "engine_speed" in signals_a
    assert "vehicle_speed" in signals_a

    print("ECU A pipeline standardization: PASSED")

    # Test 2: ECU B
    pipeline.configure_ecu_profile(
        manager,
        "ELYNDRA_VEHICLE_B"
    )

    frame_b = CanFrame(
        timestamp=1000.1,
        arbitration_id=512,
        data=bytes.fromhex("10 27 5A 00 00 00 00 00")
    )

    results_b = list(pipeline.process_frames([frame_b]))

    assert len(results_b) == 1

    record_b = results_b[0]

    signals_b = record_b["standardized_data"]["signals"]

    assert "battery_voltage" in signals_b
    assert "engine_temperature" in signals_b

    assert signals_b["battery_voltage"]["value"] == 100.0
    assert signals_b["engine_temperature"]["value"] == 50

    print("ECU B pipeline standardization: PASSED")

    # Test 3: Original output compatibility
    required_fields = [
        "frame",
        "label",
        "validation",
        "decoded_data",
        "standardized_data"
    ]

    for field in required_fields:
        assert field in record_b

    print("Pipeline output compatibility: PASSED")

    # Test 4: ECU switching
    old_frame_result = list(
        pipeline.process_frames([frame_a])
    )

    assert old_frame_result[0]["decoded_data"]["decoded"] is False
    assert old_frame_result[0]["standardized_data"]["signals"] == {}

    print("ECU switching: PASSED")

    # Test 5: Pipeline counters
    assert pipeline.processed_count == 3
    assert pipeline.decoded_count == 2
    assert pipeline.unknown_count == 1

    print("Pipeline counters: PASSED")

    print("\nALL PIPELINE STANDARDIZATION TESTS PASSED!")


if __name__ == "__main__":
    run_test()
