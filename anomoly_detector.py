from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import precision_recall_fscore_support, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent


def load_normal_profile(profile_path: Path = ROOT / "data" / "normal_profile.json") -> dict:
    with open(profile_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return {int(k, 16): v for k, v in raw.items()}


def load_window_dataset(windows_dir: Path = ROOT / "data" / "windows") -> pd.DataFrame:
    """
    Load per-window features/labels created by make_windows.py.
    Update this loader if your make_windows.py saves .parquet/.csv instead of .npz.
    """
    frames: list[pd.DataFrame] = []
    for name in ("dos", "fuzzy", "rpm", "gear"):
        npz_path = windows_dir / f"{name}.npz"
        pq_path = windows_dir / f"{name}.parquet"
        csv_path = windows_dir / f"{name}.csv"

        if npz_path.exists():
            d = np.load(npz_path, allow_pickle=True)
            df = pd.DataFrame({k: d[k] for k in d.files if d[k].ndim == 1})
        elif pq_path.exists():
            df = pd.read_parquet(pq_path)
        elif csv_path.exists():
            df = pd.read_csv(csv_path)
        else:
            continue

        df["capture"] = name
        frames.append(df)

    if not frames:
        raise FileNotFoundError(f"No window files found in {windows_dir}. Check make_windows.py output.")
    return pd.concat(frames, ignore_index=True)


def add_profile_relative_features(df: pd.DataFrame, profile: dict[int, dict]) -> tuple[pd.DataFrame, list[str]]:
    """
    Select numeric window features and add normal-profile z-scores / ratios where matching
    per-window count columns exist (e.g., cnt_0x316, cnt_0x43f, cnt_0x0).
    """
    work = df.copy()
    ignore_cols = {"capture", "wid", "label", "y_frac", "is_anomaly", "fault_class"}
    base_num_cols = [
        c for c in work.columns
        if c not in ignore_cols and pd.api.types.is_numeric_dtype(work[c])
    ]

    extra_cols: list[str] = []
    for can_id, stats in profile.items():
        # Support common naming conventions like cnt_0x316 or count_316
        candidates = [f"cnt_{hex(can_id)}", f"count_{hex(can_id)}", f"cnt_{can_id}"]
        col = next((c for c in candidates if c in work.columns), None)
        if col is not None:
            mean_c = float(stats.get("win_count_mean", 0.0))
            std_c = max(float(stats.get("win_count_std", 1.0)), 1e-3)
            z_col = f"{col}__z"
            work[z_col] = (work[col].astype(float) - mean_c) / std_c
            extra_cols.append(z_col)

    feature_cols = base_num_cols + extra_cols
    X = work[feature_cols].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return X, feature_cols


def fit_anomaly_detector(
    X_train_clean: pd.DataFrame,
    contamination: float = 0.01,
    random_state: int = 42,
) -> Pipeline:
    """Fit Isolation Forest strictly on clean (label == 0) windows."""
    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "iso_forest",
                IsolationForest(
                    n_estimators=200,
                    max_samples="auto",
                    contamination=contamination,
                    n_jobs=-1,
                    random_state=random_state,
                ),
            ),
        ]
    )
    pipe.fit(X_train_clean)
    return pipe


def score_windows(model: Pipeline, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """
    Returns:
      - anomaly_score: higher means more anomalous (continuous score for ROC/PR & Step 9 severity)
      - pred_anomaly: 1 if flagged anomalous by IsolationForest, else 0
    """
    raw_pred = model.predict(X)  # 1 = normal, -1 = anomaly
    pred_anomaly = (raw_pred == -1).astype(np.int8)
    anomaly_score = (-model.decision_function(X)).astype(np.float32)
    return anomaly_score, pred_anomaly


def evaluate_anomaly_detector(
    df: pd.DataFrame,
    anomaly_score: np.ndarray,
    pred_anomaly: np.ndarray,
) -> None:
    y_true = (df["label"].astype(int) != 0).to_numpy()
    auc = roc_auc_score(y_true, anomaly_score)
    prec, rec, f1, _ = precision_recall_fscore_support(y_true, pred_anomaly, average="binary", zero_division=0)

    print(f"Overall Binary ROC-AUC: {auc:.4f} | Precision: {prec:.4f} | Recall: {rec:.4f} | F1: {f1:.4f}")
    for cls_id in sorted(df["label"].unique()):
        m = df["label"].to_numpy() == cls_id
        recall_c = float(pred_anomaly[m].mean())
        mean_s = float(anomaly_score[m].mean())
        print(f"  Class {cls_id} (n={m.sum()}): flagged_rate={recall_c:.4f}, mean_anomaly_score={mean_s:.4f}")


if __name__ == "__main__":
    profile = load_normal_profile()
    df = load_window_dataset()

    # Leave-one-capture-out example (train clean windows from 3 captures, test on the held-out capture)
    test_capture = "rpm"
    train_df = df[(df["capture"] != test_capture) & (df["label"].astype(int) == 0)].copy()
    test_df = df[df["capture"] == test_capture].copy()

    X_train, feat_cols = add_profile_relative_features(train_df, profile)
    X_test, _ = add_profile_relative_features(test_df, profile)

    model = fit_anomaly_detector(X_train, contamination=0.01)
    scores, preds = score_windows(model, X_test)

    print(f"Features used ({len(feat_cols)}): {feat_cols[:8]}{'...' if len(feat_cols) > 8 else ''}")
    evaluate_anomaly_detector(test_df, scores, preds)