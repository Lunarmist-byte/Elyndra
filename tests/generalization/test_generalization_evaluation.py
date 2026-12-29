
import pandas as pd
import pytest

from src.generalization.generalization_evaluation import (
    evaluate_held_out_generalization,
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


@pytest.mark.parametrize(
    "group_column,train_groups,test_groups",
    [
        ("vehicle_id", ["V1", "V2"], ["V3"]),
        ("trip_id", ["T1", "T2", "T3", "T4"], ["T5", "T6"]),
        ("condition", ["normal", "high_load"], ["low_load"]),
    ],
)
def test_held_out_generalization(
    sample_data, tmp_path, group_column, train_groups, test_groups
):
    train_data = sample_data[
        sample_data[group_column].isin(train_groups)
    ].copy()

    test_data = sample_data[
        sample_data[group_column].isin(test_groups)
    ].copy()

    overall, groups = evaluate_held_out_generalization(
        train_data=train_data,
        test_data=test_data,
        target_pairs={
            "torque": ("actual_torque", "predicted_torque"),
            "fuel": ("actual_fuel", "predicted_fuel"),
        },
        group_column=group_column,
        output_dir=tmp_path,
    )

    assert (overall["evaluation_type"] == "held_out").all()
    assert (overall["training_group_count"] == len(train_groups)).all()
    assert (overall["test_group_count"] == len(test_groups)).all()
    assert (overall["samples"] == len(test_data)).all()
    assert (groups["evaluation_type"] == "held_out").all()

    assert (tmp_path / "held_out_overall_metrics.csv").exists()
    assert (tmp_path / "held_out_group_metrics.csv").exists()


def test_held_out_rejects_overlapping_groups(sample_data):
    train_data = sample_data.iloc[:4].copy()
    test_data = sample_data.iloc[2:].copy()

    with pytest.raises(ValueError, match="Data leakage detected"):
        evaluate_held_out_generalization(
            train_data,
            test_data,
            {"torque": ("actual_torque", "predicted_torque")},
            "vehicle_id",
        )


def test_held_out_rejects_missing_group_values(sample_data):
    train_data = sample_data.iloc[:4].copy()
    test_data = sample_data.iloc[4:].copy()
    test_data.loc[test_data.index[0], "vehicle_id"] = None

    with pytest.raises(ValueError, match="Missing group values"):
        evaluate_held_out_generalization(
            train_data,
            test_data,
            {"torque": ("actual_torque", "predicted_torque")},
            "vehicle_id",
        )
