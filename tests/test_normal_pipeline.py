
from pathlib import Path

from hcrl_reader import HCRLReader
from can_pipeline import CANPipeline


def main():
    print("\nELYNDRA - NORMAL DATASET PIPELINE TEST")
    print("=" * 50)

    data_path = Path("data/normal_run_data.txt")

    if not data_path.exists():
        raise FileNotFoundError(data_path)

    reader = HCRLReader(data_path)

    pipeline = CANPipeline(
        dbc_path=None,
        log_path="logs/normal_pipeline_output.csv",
    )

    processed_count = 0

    for _ in pipeline.process_frames(reader.read_frames()):
        processed_count += 1

        if processed_count % 100000 == 0:
            print("Frames processed:", processed_count)

    print("\nPIPELINE SUMMARY")
    pipeline_summary = pipeline.statistics.get_summary()

    for key, value in pipeline_summary.items():
        print(f"{key}: {value}")

    print("\nFINAL RESULT")
    print("Frames processed:", processed_count)

    output_path = Path("logs/normal_pipeline_output.csv")
    print("Output log exists:", output_path.exists())

    assert processed_count > 0, "No frames were processed"
    assert output_path.exists(), "Pipeline output log was not created"

    print("\nNORMAL DATASET PIPELINE TEST PASSED!")


if __name__ == "__main__":
    main()

