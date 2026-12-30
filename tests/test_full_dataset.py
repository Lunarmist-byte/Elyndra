
from pathlib import Path

from hcrl_reader import HCRLReader
from can_pipeline import CANPipeline


def main():
    print("\nELYNDRA - FULL HCRL DATASET TEST")
    print("=" * 50)

    data_path = Path("data/normal_run_data.txt")

    if not data_path.exists():
        raise FileNotFoundError(data_path)

    reader = HCRLReader(data_path)

    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None,
    )

    processed_count = 0

    for _ in pipeline.process_frames(reader.read_frames()):
        processed_count += 1

        if processed_count % 100000 == 0:
            print("Processed", f"{processed_count:,}", "frames")

    print("\nDATASET PROCESSING SUMMARY")
    print("-" * 50)

    summary = pipeline.statistics.get_summary()

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nFINAL RESULT")
    print("Frames processed:", f"{processed_count:,}")
    print("Output logging: Disabled")

    assert processed_count > 0
    assert summary["total_frames"] == processed_count

    print("\nFULL HCRL DATASET TEST PASSED!")


if __name__ == "__main__":
    main()
