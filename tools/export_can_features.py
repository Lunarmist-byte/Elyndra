
import csv
import statistics
from pathlib import Path

from hcrl_reader import HCRLReader
from hcrl_attack_reader import HCRLAttackReader
from can_feature_extractor import CANFeatureExtractor


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
FEATURE_DIR = BASE_DIR / "features"

WINDOW_SECONDS = 1.0

OUTPUT_COLUMNS = [
    "window_start",
    "window_end",
    "total_frames",
    "unique_can_ids",
    "frames_per_second",
    "mean_frames_per_can_id",
    "max_frames_per_can_id",
    "min_frames_per_can_id",
    "std_frames_per_can_id",
    "out_of_order_timestamps",
    "normal_frames",
    "attack_frames",
    "attack_ratio",
    "target_label",
]


def export_dataset(dataset_name, reader, known_normal=False):

    output_path = FEATURE_DIR / f"{dataset_name}_features.csv"

    extractor = CANFeatureExtractor(
        window_seconds=WINDOW_SECONDS
    )

    window_count = 0

    with output_path.open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=OUTPUT_COLUMNS
        )

        writer.writeheader()

        for feature in extractor.extract(reader.read_frames()):

            id_counts = list(
                feature["frames_per_can_id"].values()
            )

            if id_counts:
                mean_count = statistics.mean(id_counts)
                max_count = max(id_counts)
                min_count = min(id_counts)
                std_count = statistics.pstdev(id_counts)
            else:
                mean_count = max_count = min_count = std_count = 0

            total = feature["total_frames"]

            if known_normal:
                normal_frames = total
                attack_frames = 0
                target_label = "normal"
            else:
                normal_frames = feature["normal_frames"]
                attack_frames = feature["attack_frames"]
                target_label = feature["window_label"]

            attack_ratio = (
                attack_frames / total * 100 if total else 0
            )

            row = {
                "window_start": feature["window_start"],
                "window_end": feature["window_end"],
                "total_frames": total,
                "unique_can_ids": feature["unique_can_ids"],
                "frames_per_second": total / WINDOW_SECONDS,
                "mean_frames_per_can_id": mean_count,
                "max_frames_per_can_id": max_count,
                "min_frames_per_can_id": min_count,
                "std_frames_per_can_id": std_count,
                "out_of_order_timestamps": (
                    feature["out_of_order_timestamps"]
                ),
                "normal_frames": normal_frames,
                "attack_frames": attack_frames,
                "attack_ratio": attack_ratio,
                "target_label": target_label,
            }

            writer.writerow(row)
            window_count += 1

    print(f"\n{dataset_name.upper()} EXPORT COMPLETE")
    print("Output:", output_path)
    print("Windows exported:", window_count)


def main():

    FEATURE_DIR.mkdir(exist_ok=True)

    print("\nELYNDRA - CAN FEATURE EXPORT")
    print("=" * 55)

    export_dataset(
        "normal",
        HCRLReader(DATA_DIR / "normal_run_data.txt"),
        known_normal=True
    )

    attack_datasets = {
        "dos": "DoS_dataset.csv",
        "fuzzy": "Fuzzy_dataset.csv",
        "rpm": "RPM_dataset.csv",
        "gear": "gear_dataset.csv",
    }

    for name, filename in attack_datasets.items():
        reader = HCRLAttackReader(DATA_DIR / filename)
        export_dataset(name, reader)

    print("\nALL FEATURE FILES UPDATED!")


if __name__ == "__main__":
    main()
