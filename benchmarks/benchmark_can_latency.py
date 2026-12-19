
from time import perf_counter
from statistics import mean, median
from pathlib import Path
import sys

# Locate the Elyndra project root.
PROJECT_DIR = Path(__file__).resolve().parents[0].parent

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from hcrl_reader import HCRLReader
from can_pipeline import CANPipeline


def main():
    print("\nELYNDRA - CAN PROCESSING LATENCY TEST")
    print("=" * 55)

    data_path = PROJECT_DIR / "data" / "normal_run_data.txt"

    if not data_path.exists():
        raise FileNotFoundError(f"CAN dataset not found: {data_path}")

    reader = HCRLReader(str(data_path))

    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None
    )

    latencies_ms = []
    maximum_samples = 10000

    for index, frame in enumerate(reader.read_frames()):

        if index >= maximum_samples:
            break

        start = perf_counter()

        # Measure processing time for one frame.
        list(pipeline.process_frames([frame]))

        end = perf_counter()

        latencies_ms.append((end - start) * 1000)

    if not latencies_ms:
        print("No CAN frames were available for measurement.")
        return

    print("\nLATENCY RESULTS")
    print("-" * 55)
    print("Samples:", len(latencies_ms))
    print("Mean:", round(mean(latencies_ms), 6), "ms")
    print("Median:", round(median(latencies_ms), 6), "ms")
    print("Maximum:", round(max(latencies_ms), 6), "ms")
    print("Minimum:", round(min(latencies_ms), 6), "ms")

    print("\nCAN PROCESSING LATENCY TEST COMPLETED!")


if __name__ == "__main__":
    main()
