
import pandas as pd
import pytest

from src.generalization.generalization_evaluation import (
    evaluate_generalization,
)


@pytest.fixture
def sample_data():
    return pd.DataFrame({
        "vehicle_id": ["V1", "V1", "V2", "V2", "V3", "V3"],
        "trip_id": ["T1", "T2", "T3", "T4", "T5", "T6"],
        "condition": [
            "normal", "normal", "high_load",
            "high_load", "low_load", "low_load"
        ],
        "actual_torque": [100, 110, 120, 130, 140, 150],
        "predicted_torque": [102, 108, 118, 132, 138, 152],
        "actual_fuel": [5, 6, 7, 8, 9, 10],
        "predicted_fuel": [5.1, 5.9, 7.2, 7.8, 8.9, 10.1],
    })


@pytest.mark.parametrize(
    "group_column",
    ["vehicle_id", "trip_id", "condition"],
)
def test_generalized_group_evaluation(
    sample_data, tmp_path, group_column
):
    overall, groups = evaluate_generalization(
        data=sample_data,
        target_pairs={
            "torque": ("actual_torque", "predicted_torque"),
            "fuel": ("actual_fuel", "predicted_fuel"),
        },
        group_column=group_column,
        output_dir=tmp_path,
    )

    assert len(overall) == 2
    assert len(groups) == sample_data[group_column].nunique() * 2
    assert (overall["samples"] == len(sample_data)).all()
    assert (overall["MAE"] >= 0).all()
    assert (overall["RMSE"] >= 0).all()

    assert (tmp_path / "overall_metrics.csv").exists()
    assert (tmp_path / "group_metrics.csv").exists()


def test_missing_group_column(sample_data):
    with pytest.raises(ValueError):
        evaluate_generalization(
            sample_data,
            {"torque": ("actual_torque", "predicted_torque")},
            "unknown_id",
        )


def test_missing_prediction_column(sample_data):
    with pytest.raises(ValueError):
        evaluate_generalization(
            sample_data,
            {"torque": ("actual_torque", "unknown_prediction")},
            "vehicle_id",
        )


def test_missing_group_values(sample_data):
    sample_data.loc[0, "vehicle_id"] = None

    with pytest.raises(ValueError):
        evaluate_generalization(
            sample_data,
            {"torque": ("actual_torque", "predicted_torque")},
            "vehicle_id",
        )
