
from time import perf_counter
from pathlib import Path

from hcrl_reader import HCRLReader
from can_pipeline import CANPipeline


def main():
    print("\nELYNDRA - CAN PIPELINE PERFORMANCE TEST")
    print("=" * 55)

    data_path = Path("data/normal_run_data.txt")

    if not data_path.exists():
        raise FileNotFoundError(data_path)

    reader = HCRLReader(str(data_path))

    # Disable logging to measure processing without disk-output overhead.
    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None
    )

    processed_frames = 0

    start_time = perf_counter()

    for _ in pipeline.process_frames(reader.read_frames()):
        processed_frames += 1

        if processed_frames % 200000 == 0:
            print("Frames processed:", processed_frames)

    end_time = perf_counter()

    elapsed_time = end_time - start_time

    throughput = (
        processed_frames / elapsed_time
        if elapsed_time > 0 else 0
    )

    print("\nPERFORMANCE RESULTS")
    print("-" * 55)
    print("Total frames:", processed_frames)
    print("Processing time:", round(elapsed_time, 3), "seconds")
    print("Processing throughput:", round(throughput, 2), "frames/second")

    print("\nVALIDATION RESULTS")
    print("-" * 55)
    print(pipeline.validator.get_summary())
    print("\nLATENCY RESULTS")
    print("-" * 55)
    print(pipeline.get_latency_summary())

    print("\nCAN PIPELINE PERFORMANCE TEST COMPLETED!")


if __name__ == "__main__":
    main()
