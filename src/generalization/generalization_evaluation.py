
from pathlib import Path

import numpy as np
import pandas as pd


def _calculate_metrics(actual, predicted):
    """Calculate regression metrics without depending on a specific model."""

    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    valid = np.isfinite(actual) & np.isfinite(predicted)
    actual = actual[valid]
    predicted = predicted[valid]

    if len(actual) == 0:
        raise ValueError("No valid prediction records available.")

    errors = actual - predicted

    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors ** 2)))

    if len(actual) < 2 or np.var(actual) == 0:
        r2 = float("nan")
    else:
        r2 = float(
            1 - np.sum(errors ** 2) /
            np.sum((actual - np.mean(actual)) ** 2)
        )

    return {
        "samples": len(actual),
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
    }


def evaluate_generalization(
    data,
    target_pairs,
    group_column,
    output_dir=None,
):
    """
    Evaluate regression predictions across unseen groups.

    Parameters
    ----------
    data : pandas.DataFrame
        Data containing actual and predicted values.

    target_pairs : dict
        Example:
        {
            "torque": ("actual_torque", "predicted_torque"),
            "fuel": ("actual_fuel", "predicted_fuel")
        }

    group_column : str
        vehicle_id, trip_id, condition, or another group column.

    output_dir : str or Path, optional
        Directory for evaluation reports.

    Returns
    -------
    overall_report, group_report
    """

    if not isinstance(data, pd.DataFrame) or data.empty:
        raise ValueError("Input data must be a non-empty DataFrame.")

    if not isinstance(target_pairs, dict) or not target_pairs:
        raise ValueError("At least one target pair is required.")

    if group_column not in data.columns:
        raise ValueError(
            f"Grouping column '{group_column}' not found."
        )

    if data[group_column].isna().any():
        raise ValueError("Missing values in grouping column.")

    overall_rows = []
    group_rows = []

    for target, columns in target_pairs.items():

        if not isinstance(columns, (tuple, list)) or len(columns) != 2:
            raise ValueError(
                f"Target '{target}' must have actual and predicted columns."
            )

        actual_col, predicted_col = columns

        for column in (actual_col, predicted_col):
            if column not in data.columns:
                raise ValueError(f"Column '{column}' not found.")

        actual = pd.to_numeric(data[actual_col], errors="coerce")
        predicted = pd.to_numeric(data[predicted_col], errors="coerce")

        valid = np.isfinite(actual) & np.isfinite(predicted)

        if not valid.any():
            raise ValueError(
                f"No valid records for target '{target}'."
            )

        valid_data = data.loc[valid].copy()
        valid_data["_actual"] = actual.loc[valid]
        valid_data["_predicted"] = predicted.loc[valid]

        overall = _calculate_metrics(
            valid_data["_actual"],
            valid_data["_predicted"],
        )

        overall_rows.append({
            "group_column": group_column,
            "target": target,
            "scope": "overall",
            "group_value": "ALL",
            **overall,
        })

        for group_value, group_data in valid_data.groupby(
            group_column, sort=True
        ):
            metrics = _calculate_metrics(
                group_data["_actual"],
                group_data["_predicted"],
            )

            group_rows.append({
                "group_column": group_column,
                "target": target,
                "group_value": group_value,
                **metrics,
            })

    overall_report = pd.DataFrame(overall_rows)
    group_report = pd.DataFrame(group_rows)

    if output_dir is not None:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        overall_report.to_csv(
            output_dir / "overall_metrics.csv",
            index=False,
        )

        group_report.to_csv(
            output_dir / "group_metrics.csv",
            index=False,
        )

    return overall_report, group_report


def evaluate_held_out_generalization(
    train_data,
    test_data,
    target_pairs,
    group_column,
    output_dir=None,
):
    """
    Evaluate predictions on groups completely excluded from training.

    The function verifies that no vehicle, trip, or operating-condition
    group occurs in both training and test data.
    """

    if not isinstance(train_data, pd.DataFrame) or train_data.empty:
        raise ValueError("Training data must be a non-empty DataFrame.")

    if not isinstance(test_data, pd.DataFrame) or test_data.empty:
        raise ValueError("Test data must be a non-empty DataFrame.")

    for name, frame in (("training", train_data), ("test", test_data)):
        if group_column not in frame.columns:
            raise ValueError(
                f"Grouping column '{group_column}' missing from {name} data."
            )

        if frame[group_column].isna().any():
            raise ValueError(
                f"Missing group values in {name} data."
            )

    train_groups = set(train_data[group_column].unique())
    test_groups = set(test_data[group_column].unique())

    overlapping_groups = train_groups.intersection(test_groups)

    if overlapping_groups:
        raise ValueError(
            "Data leakage detected: training and test groups overlap: "
            f"{sorted(overlapping_groups, key=str)}"
        )

    overall_report, group_report = evaluate_generalization(
        data=test_data,
        target_pairs=target_pairs,
        group_column=group_column,
    )

    overall_report["evaluation_type"] = "held_out"
    overall_report["training_group_count"] = len(train_groups)
    overall_report["test_group_count"] = len(test_groups)

    group_report["evaluation_type"] = "held_out"

    if output_dir is not None:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        overall_report.to_csv(
            output_dir / "held_out_overall_metrics.csv",
            index=False,
        )

        group_report.to_csv(
            output_dir / "held_out_group_metrics.csv",
            index=False,
        )

    return overall_report, group_report
