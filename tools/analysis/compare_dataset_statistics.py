import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


from hcrl_reader import HCRLReader
from hcrl_attack_reader import HCRLAttackReader
from can_statistics import CANStatistics


DATASETS = {
    "Normal": {
        "path": str(ROOT / "data" / "normal_run_data.txt"),
        "type": "normal",
    },
    "DoS": {
        "path": str(ROOT / "data" / "DoS_dataset.csv"),
        "type": "attack",
    },
    "Fuzzy": {
        "path": str(ROOT / "data" / "Fuzzy_dataset.csv"),
        "type": "attack",
    },
    "RPM": {
        "path": str(ROOT / "data" / "RPM_dataset.csv"),
        "type": "attack",
    },
    "Gear": {
        "path": str(ROOT / "data" / "gear_dataset.csv"),
        "type": "attack",
    },
}


def main():

    print("\nELYNDRA - NORMAL VS ATTACK COMPARISON")
    print("=" * 65)

    results = {}

    for name, config in DATASETS.items():

        print(f"\nProcessing {name} dataset...")

        if config["type"] == "normal":
            reader = HCRLReader(config["path"])
        else:
            reader = HCRLAttackReader(config["path"])

        statistics = CANStatistics()

        for frame in reader.read_frames():
            statistics.update(frame)

        results[name] = statistics.get_summary()

    print("\n\nDATASET COMPARISON")
    print("=" * 85)

    print(
        f"{'Dataset':<12}"
        f"{'Total Frames':>16}"
        f"{'Unique IDs':>14}"
        f"{'Duration (s)':>16}"
        f"{'Frames/sec':>16}"
    )

    print("-" * 85)

    for name, summary in results.items():

        print(
            f"{name:<12}"
            f"{summary['total_frames']:>16,}"
            f"{summary['unique_can_ids']:>14,}"
            f"{summary['duration_seconds']:>16.2f}"
            f"{summary['average_frames_per_second']:>16.2f}"
        )

    print("\n\nCAN ID FREQUENCY COMPARISON")
    print("=" * 65)

    for name, summary in results.items():

        print(f"\n{name} dataset:")

        top_ids = sorted(
            summary["frames_per_can_id"].items(),
            key=lambda item: item[1],
            reverse=True
        )[:10]

        for can_id, count in top_ids:
            print(f"  {can_id}: {count:,}")

    print("\nCOMPARISON COMPLETED!")


if __name__ == "__main__":
    main()
