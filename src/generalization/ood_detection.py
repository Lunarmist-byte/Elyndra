"""Reusable out-of-distribution detection for vehicle telemetry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


@dataclass(frozen=True)
class OODResult:
    """Result of evaluating a batch of observations."""

    predictions: pd.DataFrame
    threshold: float


class OODDetector:
    """Detect unfamiliar observations using configurable numeric features.

    Fit the detector using training/reference data, calibrate it using
    separate validation data, and evaluate new observations afterwards.
    """

    def __init__(
        self,
        feature_columns: Sequence[str],
        contamination: float = "auto",
        random_state: int = 42,
        validation_quantile: float = 0.95,
        n_estimators: int = 200,
    ) -> None:
        self.feature_columns = tuple(feature_columns)

        if not self.feature_columns:
            raise ValueError("At least one feature column is required.")

        if len(set(self.feature_columns)) != len(self.feature_columns):
            raise ValueError("Feature columns must be unique.")

        if not 0.0 < validation_quantile < 1.0:
            raise ValueError("validation_quantile must be between 0 and 1.")

        if n_estimators < 1:
            raise ValueError("n_estimators must be positive.")

        self.validation_quantile = validation_quantile
        self.model = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                (
                    "detector",
                    IsolationForest(
                        n_estimators=n_estimators,
                        contamination=contamination,
                        random_state=random_state,
                    ),
                ),
            ]
        )

        self.threshold: float | None = None
        self._fitted = False
        self._calibrated = False

    def _prepare(self, data: pd.DataFrame) -> np.ndarray:
        if not isinstance(data, pd.DataFrame):
            raise TypeError("Input must be a pandas DataFrame.")

        if data.empty:
            raise ValueError("Input dataset cannot be empty.")

        missing = [
            column for column in self.feature_columns
            if column not in data.columns
        ]
        if missing:
            raise ValueError(f"Missing required feature columns: {missing}")

        features = data.loc[:, self.feature_columns].copy()

        for column in self.feature_columns:
            original = features[column]
            converted = pd.to_numeric(original, errors="coerce")

            invalid = original.notna() & converted.isna()
            if invalid.any():
                raise ValueError(
                    f"Feature '{column}' contains non-numeric values."
                )

            features[column] = converted

        values = features.to_numpy(dtype=float)

        if np.isinf(values).any():
            raise ValueError("Feature data contains infinite values.")

        return values

    def fit(self, training_data: pd.DataFrame) -> "OODDetector":
        """Learn reference patterns from training data only."""
        values = self._prepare(training_data)

        if np.isnan(values).all(axis=0).any():
            raise ValueError(
                "A training feature contains no valid numeric observations."
            )

        if len(values) < 2:
            raise ValueError("At least two training records are required.")

        self.model.fit(values)
        self._fitted = True
        self._calibrated = False
        self.threshold = None

        return self

    def calibrate(self, validation_data: pd.DataFrame) -> float:
        """Set the anomaly threshold using separate validation data."""
        if not self._fitted:
            raise RuntimeError("Call fit() before calibrate().")

        values = self._prepare(validation_data)

        # Higher scores mean more anomalous.
        anomaly_scores = -self.model.decision_function(values)

        self.threshold = float(
            np.quantile(anomaly_scores, self.validation_quantile)
        )
        self._calibrated = True

        return self.threshold

    def predict(self, new_data: pd.DataFrame) -> OODResult:
        """Evaluate new observations after fitting and calibration."""
        if not self._fitted:
            raise RuntimeError("Call fit() before predict().")

        if not self._calibrated or self.threshold is None:
            raise RuntimeError("Call calibrate() before predict().")

        values = self._prepare(new_data)
        scores = -self.model.decision_function(values)

        labels = np.where(
            scores > self.threshold,
            "OUT_OF_DISTRIBUTION",
            "IN_DISTRIBUTION",
        )

        results = pd.DataFrame(
            {
                "anomaly_score": scores,
                "threshold": self.threshold,
                "status": labels,
            },
            index=new_data.index,
        )

        return OODResult(
            predictions=results,
            threshold=self.threshold,
        )
