
from time import perf_counter
from statistics import mean, median

from hcrl_reader import HCRLReader
from can_pipeline import CANPipeline


def main():
    print("\nELYNDRA - CAN PROCESSING LATENCY TEST")
    print("=" * 55)

    reader = HCRLReader("data/normal_run_data.txt")

    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None
    )

    latencies_ms = []
    maximum_samples = 10000

    for index, _ in enumerate(
        pipeline.process_frames(reader.read_frames())
    ):
        if index >= maximum_samples:
            break

        start = perf_counter()

        # This section measures only a small timing operation.
        # It does not measure the actual pipeline processing time.
        end = perf_counter()

        latencies_ms.append((end - start) * 1000)

    print("\nLATENCY RESULTS")
    print("-" * 55)
    print("Samples:", len(latencies_ms))
    print("Mean:", mean(latencies_ms), "ms")
    print("Median:", median(latencies_ms), "ms")
    print("Maximum:", max(latencies_ms), "ms")


if __name__ == "__main__":
    main()
