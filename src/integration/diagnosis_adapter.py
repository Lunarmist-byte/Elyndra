"""Adapter for connecting Member 2's diagnosis model."""

from collections.abc import Callable, Mapping
from typing import Any, Sequence

import pandas as pd


class DiagnosisAdapter:
    """Convert vehicle features into the diagnosis model's expected interface."""

    def __init__(
        self,
        predictor: Callable[[pd.DataFrame], Any],
        feature_columns: Sequence[str],
    ) -> None:
        if not callable(predictor):
            raise TypeError("predictor must be callable.")

        if not feature_columns:
            raise ValueError("At least one feature column is required.")

        if len(set(feature_columns)) != len(feature_columns):
            raise ValueError("Feature columns must be unique.")

        self.predictor = predictor
        self.feature_columns = tuple(feature_columns)

    def __call__(self, vehicle_data: pd.DataFrame) -> dict:
        if not isinstance(vehicle_data, pd.DataFrame):
            raise TypeError("vehicle_data must be a pandas DataFrame.")

        if vehicle_data.empty:
            raise ValueError("vehicle_data cannot be empty.")

        missing = [
            column for column in self.feature_columns
            if column not in vehicle_data.columns
        ]

        if missing:
            raise ValueError(f"Missing model features: {missing}")

        model_input = vehicle_data.loc[:, self.feature_columns].copy()

        if model_input.isna().any().any():
            raise ValueError("Model input contains missing values.")

        prediction = self.predictor(model_input)

        if not isinstance(prediction, Mapping):
            raise TypeError(
                "Diagnosis predictor must return a mapping."
            )

        return dict(prediction)
