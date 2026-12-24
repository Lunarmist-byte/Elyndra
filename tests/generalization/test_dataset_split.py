
import pandas as pd
import pytest

from src.generalization.dataset_split import split_vehicle_dataset


def test_split_preserves_all_rows(tmp_path):
    data = pd.DataFrame({
        "vehicle_id": [f"V{i}" for i in range(1, 11)],
        "speed": range(10),
        "rpm": range(1000, 1010)
    })

    input_file = tmp_path / "vehicles.csv"
    output_dir = tmp_path / "splits"

    data.to_csv(input_file, index=False)

    split_vehicle_dataset(
        input_file=str(input_file),
        output_dir=str(output_dir),
        group_column="vehicle_id"
    )

    train = pd.read_csv(output_dir / "train.csv")
    validation = pd.read_csv(output_dir / "validation.csv")
    test = pd.read_csv(output_dir / "test.csv")

    assert len(train) + len(validation) + len(test) == len(data)


def test_no_group_leakage(tmp_path):
    data = pd.DataFrame({
        "vehicle_id": [f"V{i}" for i in range(1, 11)],
        "speed": range(10)
    })

    input_file = tmp_path / "vehicles.csv"
    output_dir = tmp_path / "splits"

    data.to_csv(input_file, index=False)

    split_vehicle_dataset(
        input_file=str(input_file),
        output_dir=str(output_dir),
        group_column="vehicle_id"
    )

    train = pd.read_csv(output_dir / "train.csv")
    validation = pd.read_csv(output_dir / "validation.csv")
    test = pd.read_csv(output_dir / "test.csv")

    assert set(train.vehicle_id).isdisjoint(validation.vehicle_id)
    assert set(train.vehicle_id).isdisjoint(test.vehicle_id)
    assert set(validation.vehicle_id).isdisjoint(test.vehicle_id)
def test_trip_wise_no_leakage(tmp_path):
    data = pd.DataFrame({
        "vehicle_id": [f"V{i}" for i in range(10)],
        "trip_id": [f"T{i}" for i in range(10)],
        "speed": range(10)
    })

    input_file = tmp_path / "trips.csv"
    output_dir = tmp_path / "trip_splits"

    data.to_csv(input_file, index=False)

    split_vehicle_dataset(
        input_file=str(input_file),
        output_dir=str(output_dir),
        group_column="trip_id"
    )

    train = pd.read_csv(output_dir / "train.csv")
    validation = pd.read_csv(output_dir / "validation.csv")
    test = pd.read_csv(output_dir / "test.csv")

    assert set(train["trip_id"]).isdisjoint(validation["trip_id"])
    assert set(train["trip_id"]).isdisjoint(test["trip_id"])
    assert set(validation["trip_id"]).isdisjoint(test["trip_id"])
