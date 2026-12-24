
"""
Elyndra - Member 4
Generalized Dataset Splitting and Leakage Prevention.

Supports vehicle-wise, trip-wise and condition-wise splitting.
"""

from pathlib import Path

import numpy as np
import pandas as pd


def split_vehicle_dataset(
    input_file,
    output_dir="data/splits",
    group_column="vehicle_id",
    train_ratio=0.60,
    validation_ratio=0.20,
    test_ratio=0.20,
    random_state=42,
):
    """
    Split a dataset by a selected group column.

    Default: vehicle-wise splitting.
    Other options: trip_id, condition, driver_id, etc.
    """

    input_file = Path(input_file)
    output_dir = Path(output_dir)

    # Validate split ratios
    ratios = [train_ratio, validation_ratio, test_ratio]

    if any(not 0 < ratio < 1 for ratio in ratios):
        raise ValueError("Each split ratio must be between 0 and 1.")

    if not np.isclose(sum(ratios), 1.0):
        raise ValueError("Split ratios must add up to 1.")

    # Check input file
    if not input_file.is_file():
        raise FileNotFoundError(f"Dataset not found: {input_file}")

    df = pd.read_csv(input_file)

    if df.empty:
        raise ValueError("Dataset is empty.")

    if group_column not in df.columns:
        raise ValueError(
            f"Grouping column '{group_column}' not found."
        )

    if df[group_column].isna().any():
        raise ValueError(
            f"Missing values found in grouping column '{group_column}'."
        )

    # Identify unique groups
    groups = df[group_column].unique()
    number_of_groups = len(groups)

    if number_of_groups < 3:
        raise ValueError(
            f"At least 3 unique groups are required for three splits. "
            f"Found only {number_of_groups}."
        )

    # Calculate group counts using largest remainder allocation
    raw_counts = np.array(ratios) * number_of_groups
    counts = np.floor(raw_counts).astype(int)

    remaining = number_of_groups - counts.sum()
    fractions = raw_counts - counts
    order = np.argsort(-fractions)

    for index in order[:remaining]:
        counts[index] += 1

    # Ensure every split has at least one group
    for index in range(3):
        if counts[index] == 0:
            donor = int(np.argmax(counts))

            if counts[donor] <= 1:
                raise ValueError(
                    "Not enough groups for three non-empty splits."
                )

            counts[donor] -= 1
            counts[index] += 1

    # Shuffle groups reproducibly
    rng = np.random.default_rng(random_state)
    shuffled_groups = rng.permutation(groups)

    train_end = counts[0]
    validation_end = counts[0] + counts[1]

    train_groups = set(shuffled_groups[:train_end])
    validation_groups = set(
        shuffled_groups[train_end:validation_end]
    )
    test_groups = set(shuffled_groups[validation_end:])

    # Assign rows to datasets
    train_df = df[df[group_column].isin(train_groups)].copy()
    validation_df = df[
        df[group_column].isin(validation_groups)
    ].copy()
    test_df = df[df[group_column].isin(test_groups)].copy()

    # Verify group separation
    train_ids = set(train_df[group_column])
    validation_ids = set(validation_df[group_column])
    test_ids = set(test_df[group_column])

    if train_ids & validation_ids:
        raise RuntimeError("Leakage between training and validation.")

    if train_ids & test_ids:
        raise RuntimeError("Leakage between training and testing.")

    if validation_ids & test_ids:
        raise RuntimeError("Leakage between validation and testing.")

    # Verify row preservation
    if (
        len(train_df) + len(validation_df) + len(test_df)
        != len(df)
    ):
        raise RuntimeError("Rows were lost or duplicated.")

    if min(len(train_df), len(validation_df), len(test_df)) == 0:
        raise RuntimeError("One or more output datasets are empty.")

    # Save datasets
    output_dir.mkdir(parents=True, exist_ok=True)

    train_df.to_csv(output_dir / "train.csv", index=False)
    validation_df.to_csv(
        output_dir / "validation.csv", index=False
    )
    test_df.to_csv(output_dir / "test.csv", index=False)

    # Display report
    print("\n========== DATASET SPLIT RESULTS ==========")
    print(f"Grouping column: {group_column}")
    print(f"Total rows: {len(df)}")
    print(f"Total unique groups: {number_of_groups}")

    print(
        f"\nTraining: {len(train_df)} rows, "
        f"{len(train_ids)} groups"
    )
    print(
        f"Validation: {len(validation_df)} rows, "
        f"{len(validation_ids)} groups"
    )
    print(
        f"Testing: {len(test_df)} rows, "
        f"{len(test_ids)} groups"
    )

    print("\n========== LEAKAGE CHECK ==========")
    print(
        "Train vs Validation:",
        train_ids.isdisjoint(validation_ids)
    )
    print("Train vs Test:", train_ids.isdisjoint(test_ids))
    print(
        "Validation vs Test:",
        validation_ids.isdisjoint(test_ids)
    )

    print("\nSUCCESS: No group leakage detected.")
    print(f"Files saved in: {output_dir.resolve()}")

    return train_df, validation_df, test_df


if __name__ == "__main__":

    split_vehicle_dataset(
        input_file="data/vehicle_dataset.csv",
        output_dir="data/splits",
        group_column="trip_id",
    )
