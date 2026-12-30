"""Step 5: unsupervised anomaly detection on CAN window features (Linux).

Detectors are trained on NORMAL windows only. Pre-processing: log1p -> z-score (std floored so features that
are constant in normal traffic still give a strong signal when they move) -> clip. The alarm threshold is a
quantile of scores on held-out normal windows (target false-alarm rate), never on attack data.

    det = AnomalyDetector("iforest").fit(X_train, X_val, names, target_far=0.01)
    det.score(X)  -> anomaly score (higher = more abnormal);   det.predict(X) -> bool alarm
    det.save(path) / AnomalyDetector.load(path)       (load from a process that imports this module)
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.neural_network import MLPRegressor
from sklearn.svm import OneClassSVM

MODELS = ("iforest", "ocsvm", "pca", "autoencoder")


class WindowScaler:
    def __init__(self, min_scale: float = 0.05, clip: float = 25.0):
        self.min_scale, self.clip = min_scale, clip

    def fit(self, X):
        L = np.log1p(np.maximum(X, 0.0))
        self.mean_ = L.mean(0)
        self.scale_ = np.maximum(L.std(0), self.min_scale)
        return self

    def transform(self, X):
        L = np.log1p(np.maximum(X, 0.0))
        return np.clip((L - self.mean_) / self.scale_, -self.clip, self.clip)


class AnomalyDetector:
    def __init__(self, model: str = "iforest", seed: int = 0, ocsvm_max_train: int = 4000):
        if model not in MODELS:
            raise ValueError(f"model must be one of {MODELS}")
        self.model_name, self.seed, self.ocsvm_max_train = model, seed, ocsvm_max_train

    # ---- feature selection (drop capture-specific columns)
    @staticmethod
    def select_columns(names, exclude=()):
        ex = set(exclude)
        return [i for i, n in enumerate(names) if n not in ex]

    def _fit_model(self, Z):
        m = self.model_name
        if m == "iforest":
            self.model_ = IsolationForest(n_estimators=300, random_state=self.seed).fit(Z)
        elif m == "ocsvm":
            rng = np.random.default_rng(self.seed)
            sub = Z if len(Z) <= self.ocsvm_max_train else Z[rng.choice(len(Z), self.ocsvm_max_train, replace=False)]
            self.model_ = OneClassSVM(kernel="rbf", gamma="scale", nu=0.01).fit(sub)
        elif m == "pca":
            self.model_ = PCA(n_components=0.95, random_state=self.seed).fit(Z)
        else:  # autoencoder (scikit-learn MLP, no torch dependency)
            self.model_ = MLPRegressor(hidden_layer_sizes=(32, 8, 32), activation="relu", max_iter=400,
                                       random_state=self.seed, early_stopping=True, validation_fraction=0.1,
                                       n_iter_no_change=15).fit(Z, Z)

    def _raw_score(self, Z):
        m = self.model_name
        if m == "iforest":
            return -self.model_.score_samples(Z)
        if m == "ocsvm":
            return -self.model_.decision_function(Z)
        if m == "pca":
            R = self.model_.inverse_transform(self.model_.transform(Z))
            return ((Z - R) ** 2).mean(1)
        return ((Z - self.model_.predict(Z)) ** 2).mean(1)

    def fit(self, X_train, X_val, names, target_far: float = 0.01, exclude=()):
        if not 0 < target_far < 0.5:
            raise ValueError("target_far must be in (0, 0.5)")
        self.names_all_ = list(map(str, names))
        self.cols_ = self.select_columns(self.names_all_, exclude)
        self.feature_names_ = [self.names_all_[i] for i in self.cols_]
        self.scaler_ = WindowScaler().fit(X_train[:, self.cols_])
        self._fit_model(self.scaler_.transform(X_train[:, self.cols_]))
        self.target_far_ = target_far
        v = self.score(X_val)
        self.threshold_ = float(np.quantile(v, 1.0 - target_far))
        return self

    def score(self, X):
        return self._raw_score(self.scaler_.transform(np.atleast_2d(X)[:, self.cols_]))

    def predict(self, X):
        return self.score(X) > self.threshold_

    def explain(self, x, top_n: int = 5):
        """Features of one window with the largest z-score against normal (for the diagnostic report)."""
        z = self.scaler_.transform(np.atleast_2d(x)[:, self.cols_])[0]
        order = np.argsort(-np.abs(z))[:top_n]
        return [{"feature": self.feature_names_[i], "z_score": round(float(z[i]), 2)} for i in order]

    def diagnose(self, x, top_n: int = 5) -> dict:
        """One window's feature vector -> report in the shared schema (unlabelled anomaly or healthy).
        Confidence is an uncalibrated heuristic from score / threshold; calibrated confidence comes in step 9."""
        score = float(self.score(x)[0])
        ratio = score / self.threshold_ if self.threshold_ > 0 else float("inf")
        ev = {"anomaly_score": round(score, 4), "threshold": round(self.threshold_, 4), "score_over_threshold": round(ratio, 2),
              "top_deviating_features": self.explain(x, top_n), "model": self.model_name}
        if ratio <= 1.0:
            return {"status": "HEALTHY", "fault_category": "NONE", "is_calibratable": False, "severity": "NONE",
                    "confidence": round(min(0.99, 0.5 + 0.49 * (1 - ratio)), 3), "source": "ML_PIPELINE",
                    "probable_causes": [], "supporting_evidence": ev}
        return {"status": "ANOMALY_UNKNOWN", "fault_category": "UNCLASSIFIED_ANOMALY", "is_calibratable": False, "severity": "LOW",
                "confidence": round(min(0.99, 0.5 + 0.49 * (1 - 1 / ratio)), 3), "source": "ML_PIPELINE",
                "probable_causes": ["CAN traffic deviates from learned normal behaviour; attack type not identified by this model",
                                    "Run the rule engine / classifier for a specific fault class"], "supporting_evidence": ev}

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)

    @staticmethod
    def load(path):
        return joblib.load(path)
