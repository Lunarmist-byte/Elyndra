import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from collections import Counter

from hcrl_attack_reader import HCRLAttackReader
from can_feature_extractor import CANFeatureExtractor

DATA_DIR = ROOT / "data"

DATASETS = {
    "DoS": "DoS_dataset.csv",
    "Fuzzy": "Fuzzy_dataset.csv",
    "RPM": "RPM_dataset.csv",
    "Gear": "gear_dataset.csv",
}

WINDOW_SIZE = 0.1


def analyze_dataset(name, filename):

    reader = HCRLAttackReader(DATA_DIR / filename)

    extractor = CANFeatureExtractor(
        window_seconds=WINDOW_SIZE
    )

    ratios = []

    for feature in extractor.extract(reader.read_frames()):

        total = feature["total_frames"]
        attacks = feature["attack_frames"]

        if total > 0:
            ratio = (attacks / total) * 100
            ratios.append(ratio)

    if not ratios:
        print(f"No windows found for {name}")
        return

    ratios.sort()

    thresholds = [0, 10, 25, 50, 75, 90]

    print(f"\nDATASET: {name}")
    print("-" * 50)

    print("Total windows:", len(ratios))
    print("Minimum attack ratio:", round(ratios[0], 2), "%")
    print("Maximum attack ratio:", round(ratios[-1], 2), "%")
    print("Average attack ratio:", round(sum(ratios) / len(ratios), 2), "%")

    print("\nWindows by attack ratio:")

    for threshold in thresholds:
        count = sum(ratio >= threshold for ratio in ratios)
        print(f"At least {threshold}%: {count}")


def main():

    print("\nELYNDRA - ATTACK RATIO ANALYSIS")
    print("=" * 60)
    print("Window size:", WINDOW_SIZE, "seconds")

    for name, filename in DATASETS.items():
        analyze_dataset(name, filename)

    print("\nATTACK RATIO ANALYSIS COMPLETED!")


if __name__ == "__main__":
    main()
