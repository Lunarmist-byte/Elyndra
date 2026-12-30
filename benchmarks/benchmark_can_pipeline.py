
from time import perf_counter
from pathlib import Path
import sys

# Locate the Elyndra project root
PROJECT_DIR = Path(__file__).resolve().parents[1]

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from hcrl_reader import HCRLReader
from can_pipeline import CANPipeline


def main():
    print("\nELYNDRA - CAN PIPELINE PERFORMANCE TEST")
    print("=" * 55)

    # Load normal CAN dataset
    data_path = PROJECT_DIR / "data" / "normal_run_data.txt"

    if not data_path.exists():
        raise FileNotFoundError(
            f"CAN dataset not found: {data_path}"
        )

    reader = HCRLReader(str(data_path))

    # Initialize CAN processing pipeline
    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None
    )

    processed_frames = 0

    # Measure complete dataset processing time
    start_time = perf_counter()

    for _ in pipeline.process_frames(reader.read_frames()):
        processed_frames += 1

        if processed_frames % 200000 == 0:
            print("Frames processed:", processed_frames)

    elapsed_time = perf_counter() - start_time

    throughput = (
        processed_frames / elapsed_time
        if elapsed_time > 0
        else 0
    )

    # Performance results
    print("\nPERFORMANCE RESULTS")
    print("-" * 55)

    print("Total frames:", processed_frames)
    print("Processing time:", round(elapsed_time, 3), "seconds")
    print(
        "Processing throughput:",
        round(throughput, 2),
        "frames/second"
    )

    # Data validation results
    print("\nVALIDATION RESULTS")
    print("-" * 55)

    print(pipeline.validator.get_summary())

    # Latency information
    print("\nLATENCY RESULTS")
    print("-" * 55)

    print(
        "Pipeline latency summary is not currently exposed "
        "by CANPipeline."
    )

    print(
        "Use benchmark_can_latency.py for separate "
        "per-frame software timing measurements."
    )

    print("\nCAN PIPELINE PERFORMANCE TEST COMPLETED!")


if __name__ == "__main__":
    main()
