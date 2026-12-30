import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hcrl_attack_reader import HCRLAttackReader
from can_feature_extractor import CANFeatureExtractor

DATA_DIR = ROOT / "data"

DATASETS = {
    "DoS": "DoS_dataset.csv",
    "Fuzzy": "Fuzzy_dataset.csv",
    "RPM": "RPM_dataset.csv",
    "Gear": "gear_dataset.csv",
}

WINDOW_SIZES = [0.1, 0.25, 0.5, 1.0]


def analyze(dataset_name, filename, window_size):

    reader = HCRLAttackReader(DATA_DIR / filename)

    extractor = CANFeatureExtractor(
        window_seconds=window_size
    )

    counts = {
        "normal": 0,
        "attack": 0,
        "mixed": 0,
        "unlabeled": 0,
    }

    for feature in extractor.extract(reader.read_frames()):
        counts[feature["window_label"]] += 1

    return counts


def main():

    print("\nELYNDRA - TIME WINDOW COMPARISON")
    print("=" * 65)

    for dataset_name, filename in DATASETS.items():

        print(f"\nDATASET: {dataset_name}")
        print("-" * 55)

        for window_size in WINDOW_SIZES:

            counts = analyze(
                dataset_name,
                filename,
                window_size
            )

            print(f"\nWindow size: {window_size} seconds")
            print("Normal windows:", counts["normal"])
            print("Attack windows:", counts["attack"])
            print("Mixed windows:", counts["mixed"])
            print("Unlabeled windows:", counts["unlabeled"])

    print("\nWINDOW SIZE ANALYSIS COMPLETED!")


if __name__ == "__main__":
    main()
