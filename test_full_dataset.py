
from time import perf_counter

from hcrl_reader import HCRLReader
from can_pipeline import CANPipeline


def main():
    dataset_path = "data/normal_run_data.txt"

    reader = HCRLReader(dataset_path)

    pipeline = CANPipeline(
        dbc_path=None,
        log_path="logs/normal_pipeline_output.csv",
    )

    print("\nELYNDRA - FULL HCRL DATASET TEST")
    print("=" * 50)

    start_time = perf_counter()

    processed = 0

    # Process frames one at a time.
    for record in pipeline.process_frames(reader.read_frames()):
        processed += 1

        if processed % 100000 == 0:
            print(f"Processed {processed:,} frames")

    elapsed = perf_counter() - start_time

    print("\nDATASET PROCESSING SUMMARY")
    print("-" * 50)

    summary = pipeline.get_summary()

    for section, values in summary.items():
        print(f"\n{section.upper()}")

        for key, value in values.items():
            print(f"{key}: {value}")

    print("\nPERFORMANCE")
    print("-" * 50)
    print(f"Processing time: {elapsed:.2f} seconds")
    print(f"Processed frames: {processed:,}")

    if elapsed > 0:
        print(f"Processing throughput: {processed / elapsed:.2f} frames/sec")

    print("\nFULL DATASET TEST COMPLETED!")


if __name__ == "__main__":
    main()
