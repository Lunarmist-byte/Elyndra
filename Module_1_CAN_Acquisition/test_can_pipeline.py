
from csv_reader import CSVReader
from can_pipeline import CANPipeline


def main():
    print("\nELYNDRA - CAN PROCESSING PIPELINE TEST")
    print("=" * 50)

    # Read recorded CAN frames
    reader = CSVReader("logs/test_can_log.csv")

    # Create the pipeline
    pipeline = CANPipeline(
        dbc_path="dbc/sample_vehicle.dbc",
        log_path="logs/pipeline_output.csv",
    )

    # Process all frames
    results = list(pipeline.process_frames(reader.read_frames()))

    # Display processed records
    print("\nProcessed CAN Records")
    print("-" * 50)

    for number, record in enumerate(results, start=1):

        print(f"\nFrame {number}")

        print("Original CAN Frame:")
        print(record["frame"])

        print("Dataset Label:")
        print(record["label"])

        print("Validation:")
        print(record["validation"])

        print("Decoded Data:")
        print(record["decoded_data"])

    # Display summary
    print("\nPipeline Summary")
    print("-" * 50)

    summary = pipeline.get_summary()

    for section, values in summary.items():
        print(f"\n{section.upper()}")

        for key, value in values.items():
            print(f"{key}: {value}")

    # Verify Member 2 handoff fields
    assert len(results) == 2

    for record in results:
        assert "frame" in record
        assert "label" in record
        assert "validation" in record
        assert "decoded_data" in record

        assert "timestamp" in record["frame"]
        assert "can_id" in record["frame"]
        assert "data" in record["frame"]

    assert results[0]["decoded_data"]["decoded"] is True
    assert results[1]["decoded_data"]["decoded"] is False

    print("\nMEMBER 2 HANDOFF VERIFICATION PASSED!")
    print("\nCAN PIPELINE TEST PASSED!")


if __name__ == "__main__":
    main()
