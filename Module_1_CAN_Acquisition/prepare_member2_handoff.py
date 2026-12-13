
from pathlib import Path
import shutil

SOURCE_FEATURES = Path("features")
GUIDE_FILE = Path("FEATURE_DATA_GUIDE.md")
HANDOFF = Path("member2_handoff")

FEATURE_FILES = [
    "normal_features.csv",
    "dos_features.csv",
    "fuzzy_features.csv",
    "rpm_features.csv",
    "gear_features.csv",
]


def main():
    print("\nELYNDRA - MEMBER 2 HANDOFF PREPARATION")
    print("=" * 50)

    if not SOURCE_FEATURES.is_dir():
        raise FileNotFoundError("features folder not found")

    if not GUIDE_FILE.is_file():
        raise FileNotFoundError("FEATURE_DATA_GUIDE.md not found")

    destination_features = HANDOFF / "features"
    destination_features.mkdir(parents=True, exist_ok=True)

    for filename in FEATURE_FILES:
        source = SOURCE_FEATURES / filename

        if not source.is_file():
            raise FileNotFoundError(f"Missing feature file: {source}")

        destination = destination_features / filename
        shutil.copy2(source, destination)

        print("Copied:", filename)

    shutil.copy2(
        GUIDE_FILE,
        HANDOFF / "FEATURE_DATA_GUIDE.md"
    )

    print("Copied: FEATURE_DATA_GUIDE.md")

    readme = HANDOFF / "HANDOFF_README.md"

    readme.write_text(
        """# ELYNDRA - Member 2 Dataset Handoff

## Contents

The features folder contains five processed CAN
traffic feature datasets:

- normal_features.csv
- dos_features.csv
- fuzzy_features.csv
- rpm_features.csv
- gear_features.csv

FEATURE_DATA_GUIDE.md explains the columns,
candidate model inputs, target labels and limitations.

## Important

- This dataset supports CAN traffic anomaly detection.
- HCRL attack labels represent injected CAN traffic,
  not confirmed mechanical vehicle faults.
- Do not use normal_frames, attack_frames,
  attack_ratio or target_label as model predictors.
- Use leakage-resistant training and testing splits.
- A verified vehicle-specific DBC is still needed
  to decode physical vehicle signals.

See FEATURE_DATA_GUIDE.md before model training.
""",
        encoding="utf-8"
    )

    print("Created: HANDOFF_README.md")

    print("\nHANDOFF CONTENTS")
    print("-" * 50)

    for path in sorted(HANDOFF.rglob("*")):
        if path.is_file():
            print(path)

    print("\nMEMBER 2 HANDOFF PREPARATION COMPLETED!")


if __name__ == "__main__":
    main()
