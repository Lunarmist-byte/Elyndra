
from can_frame import CanFrame
from can_pipeline import CANPipeline
from ecu_config_manager import ECUConfigManager


def main():

    print("\nELYNDRA - PIPELINE DUPLICATE DETECTION TEST")
    print("=" * 55)

    manager = ECUConfigManager()

    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None,
        duplicate_window_seconds=0.001
    )

    pipeline.configure_ecu_profile(
        manager,
        "ELYNDRA_DEFAULT_001"
    )

    # Same CAN ID and payload, received within 1 ms
    frames = [
        CanFrame(
            timestamp=1.0000,
            arbitration_id=0x350,
            data=bytes.fromhex("05 28 84 66 6d 00 00 a2"),
            source="test"
        ),
        CanFrame(
            timestamp=1.0005,
            arbitration_id=0x350,
            data=bytes.fromhex("05 28 84 66 6d 00 00 a2"),
            source="test"
        )
    ]

    records = list(pipeline.process_frames(frames))

    assert len(records) == 2, "Both frames should be processed"

    first_quality = records[0]["quality_data"]
    second_quality = records[1]["quality_data"]

    assert first_quality is not None
    assert second_quality is not None

    # Verify raw payload preservation
    first_raw = records[0]["standardized_data"]["raw_data"]
    second_raw = records[1]["standardized_data"]["raw_data"]

    assert first_raw == "05 28 84 66 6d 00 00 a2"
    assert second_raw == first_raw

    print("Raw CAN payload preservation: PASSED")

    # First frame should not be a duplicate
    first_duplicates = [
        warning for warning in first_quality["warnings"]
        if warning["type"] == "possible_duplicate_frame"
    ]

    assert len(first_duplicates) == 0

    print("First frame duplicate check: PASSED")

    # Second frame should be detected as a possible duplicate
    second_duplicates = [
        warning for warning in second_quality["warnings"]
        if warning["type"] == "possible_duplicate_frame"
    ]

    assert len(second_duplicates) == 1

    print("Second frame duplicate detection: PASSED")

    # Verify pipeline counters
    assert pipeline.processed_count == 2

    print("Pipeline frame counter: PASSED")

    print("\nALL PIPELINE DUPLICATE DETECTION TESTS PASSED!")


if __name__ == "__main__":
    main()
