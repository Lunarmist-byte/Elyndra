
import csv
import math
from pathlib import Path

FEATURE_DIR = Path(__file__).resolve().parent.parent / "features"

EXPECTED_ROWS = {
    "normal_features.csv": 508,
    "dos_features.csv": 2813,
    "fuzzy_features.csv": 2950,
    "rpm_features.csv": 2436,
    "gear_features.csv": 2433,
}

EXPECTED_COLUMNS = [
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


def verify_file(filename, expected_rows):

    path = FEATURE_DIR / filename
    row_count = 0
    label_counts = {}

    with path.open("r", newline="", encoding="utf-8") as file:

        reader = csv.DictReader(file)

        assert reader.fieldnames == EXPECTED_COLUMNS, (
            f"Incorrect columns in {filename}"
        )

        for row in reader:

            row_count += 1

            for column in EXPECTED_COLUMNS[:-1]:
                value = float(row[column])
                assert math.isfinite(value), (
                    f"Invalid value in {filename}: {column}"
                )

            total = int(row["total_frames"])
            normal = int(row["normal_frames"])
            attack = int(row["attack_frames"])
            ratio = float(row["attack_ratio"])

            assert total > 0
            assert normal + attack <= total
            assert 0 <= ratio <= 100

            expected_ratio = attack / total * 100

            assert math.isclose(
                ratio, expected_ratio, abs_tol=0.000001
            ), f"Incorrect attack ratio in {filename}"

            label = row["target_label"]
            label_counts[label] = label_counts.get(label, 0) + 1

    assert row_count == expected_rows

    if filename == "normal_features.csv":
        assert set(label_counts) == {"normal"}

    print(f"\n{filename}: PASSED")
    print("Rows:", row_count)
    print("Labels:", label_counts)


def main():

    print("\nELYNDRA - UPDATED FEATURE VALIDATION")
    print("=" * 55)

    for filename, expected_rows in EXPECTED_ROWS.items():
        verify_file(filename, expected_rows)

    print("\nALL UPDATED FEATURE FILES VERIFIED!")


if __name__ == "__main__":
    main()
