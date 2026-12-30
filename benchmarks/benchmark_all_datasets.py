
from time import perf_counter
from collections import Counter
from pathlib import Path
import sys

# Locate the Elyndra project root.
PROJECT_DIR = Path(__file__).resolve().parents[0].parent

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from can_pipeline import CANPipeline
from ecu_config_manager import ECUConfigManager
from hcrl_reader import HCRLReader
from hcrl_attack_reader import HCRLAttackReader


DATASETS = [
    {"name": "Normal", "path": "normal_run_data.txt", "type": "normal"},
    {"name": "DoS", "path": "DoS_dataset.csv", "type": "attack"},
    {"name": "Fuzzy", "path": "Fuzzy_dataset.csv", "type": "attack"},
    {"name": "RPM", "path": "RPM_dataset.csv", "type": "attack"},
    {"name": "Gear", "path": "gear_dataset.csv", "type": "attack"}
]


def run_benchmark():

    print("\nELYNDRA - FIVE DATASET BENCHMARK")
    print("=" * 70)

    manager = ECUConfigManager()

    results = []
    total_warning_counts = Counter()

    total_frames = 0
    total_decoded = 0
    total_unknown = 0
    total_processing_time = 0

    for dataset in DATASETS:

        print(f"\nProcessing: {dataset['name']}")
        print("-" * 50)

        data_path = PROJECT_DIR / "data" / dataset["path"]

        if not data_path.exists():
            raise FileNotFoundError(f"Dataset not found: {data_path}")

        pipeline = CANPipeline(
            dbc_path=None,
            log_path=None
        )

        pipeline.configure_ecu_profile(
            manager,
            "ELYNDRA_DEFAULT_001"
        )

        if dataset["type"] == "normal":
            reader = HCRLReader(str(data_path))
        else:
            reader = HCRLAttackReader(str(data_path))

        warning_counts = Counter()
        start_time = perf_counter()
        processed = 0

        for record in pipeline.process_frames(reader.read_frames()):

            processed += 1

            quality = record.get("quality_data")

            if quality:
                for warning in quality.get("warnings", []):
                    warning_counts[
                        warning.get("type", "unknown_warning")
                    ] += 1

        processing_time = perf_counter() - start_time

        throughput = (
            processed / processing_time
            if processing_time > 0 else 0
        )

        total_frames += processed
        total_decoded += pipeline.decoded_count
        total_unknown += pipeline.unknown_count
        total_processing_time += processing_time

        total_warning_counts.update(warning_counts)

        results.append({
            "name": dataset["name"],
            "frames": processed,
            "time": processing_time,
            "throughput": throughput,
            "warnings": sum(warning_counts.values())
        })

        print(f"Processed frames: {processed}")
        print(f"Processing time: {processing_time:.3f} seconds")
        print(f"Throughput: {throughput:.2f} frames/second")
        print(f"Quality warnings: {sum(warning_counts.values())}")

    print("\nFINAL BENCHMARK SUMMARY")
    print("=" * 70)

    for item in results:
        print(
            f"{item['name']:10} | "
            f"{item['frames']:10} frames | "
            f"{item['time']:8.3f} sec | "
            f"{item['throughput']:12.2f} fps | "
            f"Warnings: {item['warnings']}"
        )

    overall_throughput = (
        total_frames / total_processing_time
        if total_processing_time > 0 else 0
    )

    print("-" * 70)
    print(f"Total frames: {total_frames}")
    print(f"Total processing time: {total_processing_time:.3f} seconds")
    print(f"Overall throughput: {overall_throughput:.2f} fps")

    print("\nCOMBINED PIPELINE COUNTERS")
    print(f"Processed: {total_frames}")
    print(f"Decoded: {total_decoded}")
    print(f"Unknown: {total_unknown}")

    print("\nQUALITY WARNING BREAKDOWN")

    for warning_type, count in total_warning_counts.most_common():
        print(f"{warning_type}: {count}")

    print(f"Total warnings: {sum(total_warning_counts.values())}")
    print("\nFIVE DATASET BENCHMARK COMPLETED!")


if __name__ == "__main__":
    run_benchmark()
