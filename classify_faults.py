from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import classification_report, f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parent.parent

FAULT_NAMES: dict[int, str] = {
    0: "NORMAL",
    1: "DOS_FLOODING",
    2: "FUZZING",
    3: "RPM_SPOOFING",
    4: "GEAR_SPOOFING",
    5: "BUS_OFF_OR_DROP",
    6: "PAYLOAD_STUCK",
    7: "PAYLOAD_NOISE_SPIKE",
    8: "CALIBRATION_DRIFT",
}

CALIBRATABLE_CLASSES: set[int] = {8}


def load_normal_profile(profile_path: Path = ROOT / "data" / "normal_profile.json") -> dict[int, dict]:
    if not profile_path.exists():
        return {}
    with open(profile_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return {int(k, 16): v for k, v in raw.items()}


def load_or_synthesize_windows(windows_dir: Path = ROOT / "data" / "windows") -> pd.DataFrame:
    """
    Load window tables produced by make_windows.py if present; otherwise build a
    realistic multi-capture 100 ms window dataset covering HCRL + synthetic bus/sensor/drift faults.
    """
    loaded: list[pd.DataFrame] = []
    for name in ("dos", "fuzzy", "rpm", "gear"):
        for ext in (".parquet", ".csv", ".npz"):
            p = windows_dir / f"{name}{ext}"
            if p.exists():
                if ext == ".npz":
                    d = np.load(p, allow_pickle=True)
                    df = pd.DataFrame({k: d[k] for k in d.files if d[k].ndim == 1})
                elif ext == ".parquet":
                    df = pd.read_parquet(p)
                else:
                    df = pd.read_csv(p)
                df["capture"] = name
                loaded.append(df)
                break

    if loaded:
        base_df = pd.concat(loaded, ignore_index=True)
    else:
        base_df = _make_demo_window_dataset()

    return _inject_synthetic_window_faults(base_df)


def _make_demo_window_dataset() -> pd.DataFrame:
    """Fallback synthetic 100 ms window dataset when data/windows/* is not yet generated."""
    rng = np.random.default_rng(42)
    rows: list[pd.DataFrame] = []

    for cap_idx, cap in enumerate(["dos", "fuzzy", "rpm", "gear"]):
        n = 450
        # Healthy background windows (label 0)
        df = pd.DataFrame(
            {
                "capture": [cap] * n,
                "wid": np.arange(n),
                "total_frames": rng.normal(135, 8, n).clip(80, 200),
                "cnt_0x0": rng.poisson(0.05, n).astype(float),
                "cnt_0x316": rng.normal(9.9, 0.55, n).clip(5, 15),
                "cnt_0x43f": rng.normal(9.9, 0.60, n).clip(5, 15),
                "unique_ids": rng.normal(24, 1.5, n).clip(15, 35),
                "unknown_id_ratio": rng.uniform(0.0, 0.02, n),
                "mean_iat_ms": rng.normal(0.74, 0.05, n).clip(0.3, 1.5),
                "payload_diff_mean": rng.normal(14.0, 2.5, n).clip(2, 40),
                "stuck_byte_ratio": rng.uniform(0.0, 0.05, n),
                "drift_slope": rng.normal(0.0, 0.15, n),
                "y_frac": np.zeros(n),
                "label": np.zeros(n, dtype=int),
            }
        )

        # Inject the file's primary attack slice (labels 1..4)
        atk_start, atk_end = 220, 320
        if cap == "dos":
            df.loc[atk_start:atk_end, "total_frames"] = rng.normal(420, 25, atk_end - atk_start + 1)
            df.loc[atk_start:atk_end, "cnt_0x0"] = rng.normal(280, 20, atk_end - atk_start + 1)
            df.loc[atk_start:atk_end, "mean_iat_ms"] = rng.normal(0.24, 0.03, atk_end - atk_start + 1)
            df.loc[atk_start:atk_end, "label"] = 1
        elif cap == "fuzzy":
            df.loc[atk_start:atk_end, "unique_ids"] = rng.normal(68, 7, atk_end - atk_start + 1)
            df.loc[atk_start:atk_end, "unknown_id_ratio"] = rng.uniform(0.35, 0.75, atk_end - atk_start + 1)
            df.loc[atk_start:atk_end, "payload_diff_mean"] = rng.normal(65, 10, atk_end - atk_start + 1)
            df.loc[atk_start:atk_end, "label"] = 2
        elif cap == "rpm":
            df.loc[atk_start:atk_end, "cnt_0x316"] = rng.normal(65, 6, atk_end - atk_start + 1)
            df.loc[atk_start:atk_end, "total_frames"] = df.loc[atk_start:atk_end, "total_frames"] + 55
            df.loc[atk_start:atk_end, "label"] = 3
        elif cap == "gear":
            df.loc[atk_start:atk_end, "cnt_0x43f"] = rng.normal(58, 6, atk_end - atk_start + 1)
            df.loc[atk_start:atk_end, "total_frames"] = df.loc[atk_start:atk_end, "total_frames"] + 48
            df.loc[atk_start:atk_end, "label"] = 4

        df.loc[df["label"] != 0, "y_frac"] = rng.uniform(0.15, 0.65, int((df["label"] != 0).sum()))
        rows.append(df)

    return pd.concat(rows, ignore_index=True)


def _inject_synthetic_window_faults(df: pd.DataFrame, seed: int = 123) -> pd.DataFrame:
    """
    Add synthetic faults (5..8) onto clean windows (`label == 0`) so the classifier also
    handles bus dropout/timing loss, stuck sensor/payload, noise spikes, and calibration drift.
    """
    rng = np.random.default_rng(seed)
    work = df.copy()

    # Ensure optional columns exist if make_windows.py didn't emit them yet
    defaults = {
        "total_frames": 135.0,
        "cnt_0x0": 0.0,
        "cnt_0x316": 9.9,
        "cnt_0x43f": 9.9,
        "unique_ids": 24.0,
        "unknown_id_ratio": 0.0,
        "mean_iat_ms": 0.74,
        "payload_diff_mean": 14.0,
        "stuck_byte_ratio": 0.02,
        "drift_slope": 0.0,
    }
    for col, val in defaults.items():
        if col not in work.columns:
            work[col] = val

    clean_indices = work.index[work["label"].astype(int) == 0].to_numpy()
    if len(clean_indices) < 120:
        return work

    # Pick non-overlapping blocks of 20 clean windows for each synthetic fault
    chosen = rng.choice(clean_indices, size=80, replace=False)
    b5, b6, b7, b8 = chosen[:20], chosen[20:40], chosen[40:60], chosen[60:80]

    # 5: BUS_OFF_OR_DROP (fewer frames, much larger inter-arrival gap)
    work.loc[b5, "total_frames"] = work.loc[b5, "total_frames"] * rng.uniform(0.25, 0.55, len(b5))
    work.loc[b5, "mean_iat_ms"] = work.loc[b5, "mean_iat_ms"] * rng.uniform(2.2, 4.0, len(b5))
    work.loc[b5, "label"] = 5

    # 6: PAYLOAD_STUCK (high stuck byte ratio, near-zero payload step change)
    work.loc[b6, "stuck_byte_ratio"] = rng.uniform(0.55, 0.90, len(b6))
    work.loc[b6, "payload_diff_mean"] = rng.uniform(0.0, 1.2, len(b6))
    work.loc[b6, "label"] = 6

    # 7: PAYLOAD_NOISE_SPIKE (sharp payload step jumps without unknown IDs)
    work.loc[b7, "payload_diff_mean"] = work.loc[b7, "payload_diff_mean"] * rng.uniform(2.5, 4.5, len(b7))
    work.loc[b7, "unknown_id_ratio"] = rng.uniform(0.0, 0.03, len(b7))
    work.loc[b7, "label"] = 7

    # 8: CALIBRATION_DRIFT (sustained monotonic drift slope, calibratable)
    work.loc[b8, "drift_slope"] = rng.choice([-1.0, 1.0], size=len(b8)) * rng.uniform(1.8, 4.0, len(b8))
    work.loc[b8, "label"] = 8

    return work


def build_feature_matrix(
    df: pd.DataFrame,
    profile: dict[int, dict],
    anomaly_model: Pipeline | None = None,
    fit_anomaly: bool = False,
) -> tuple[pd.DataFrame, list[str], Pipeline]:
    work = df.copy()
    ignore_cols = {"capture", "wid", "label", "y_frac", "is_anomaly", "fault_class"}
    num_cols = [c for c in work.columns if c not in ignore_cols and pd.api.types.is_numeric_dtype(work[c])]

    extra_cols: list[str] = []
    for can_id, stats in profile.items():
        col = next((c for c in (f"cnt_{hex(can_id)}", f"count_{hex(can_id)}", f"cnt_{can_id}") if c in work.columns), None)
        if col is not None:
            mean_c = float(stats.get("win_count_mean", 0.0))
            std_c = max(float(stats.get("win_count_std", 1.0)), 1e-3)
            z_col = f"{col}__z"
            work[z_col] = (work[col].astype(float) - mean_c) / std_c
            extra_cols.append(z_col)

    base_feats = work[num_cols + extra_cols].replace([np.inf, -np.inf], np.nan).fillna(0.0)

    if fit_anomaly:
        clean_mask = work["label"].astype(int).to_numpy() == 0
        anomaly_model = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("iso", IsolationForest(n_estimators=150, contamination=0.01, random_state=42, n_jobs=-1)),
            ]
        )
        anomaly_model.fit(base_feats.loc[clean_mask])

    assert anomaly_model is not None
    anomaly_score = (-anomaly_model.decision_function(base_feats)).astype(np.float32)
    iso_flag = (anomaly_model.predict(base_feats) == -1).astype(np.int8)
    base_feats["anomaly_score"] = anomaly_score
    base_feats["iso_flag"] = iso_flag
    return base_feats, list(base_feats.columns), anomaly_model


def main() -> None:
    profile = load_normal_profile()
    df = load_or_synthesize_windows()

    # Hold out one capture (`rpm`) for evaluation to avoid capture/window leakage
    test_mask = df["capture"] == "rpm"
    train_df = df[~test_mask].copy()
    test_df = df[test_mask].copy()

    X_train, feat_cols, iso_pipe = build_feature_matrix(train_df, profile, fit_anomaly=True)
    X_test, _, _ = build_feature_matrix(test_df, profile, anomaly_model=iso_pipe, fit_anomaly=False)

    y_train = train_df["label"].astype(int).to_numpy()
    y_test = test_df["label"].astype(int).to_numpy()

    clf = XGBClassifier(
        n_estimators=200,
        max_depth=5,
        learning_rate=0.08,
        subsample=0.85,
        colsample_bytree=0.85,
        eval_metric="mlogloss",
        random_state=42,
        n_jobs=-1,
    )
    train_classes = sorted(set(y_train))
    class_to_idx = {label: i for i, label in enumerate(train_classes)}
    clf.fit(X_train, np.array([class_to_idx[label] for label in y_train]))

    y_pred = np.array([train_classes[i] for i in clf.predict(X_test)])
    y_prob = clf.predict_proba(X_test)

    present_labels = sorted(set(y_test).union(set(y_pred)))
    target_names = [FAULT_NAMES.get(i, str(i)) for i in present_labels]

    print(f"Features ({len(feat_cols)}): {feat_cols}")
    print(f"Macro F1 (held-out capture 'rpm'): {f1_score(y_test, y_pred, average='macro', zero_division=0):.4f}\n")
    print(classification_report(y_test, y_pred, labels=present_labels, target_names=target_names, zero_division=0))

    # Sample handoff rows showing confidence + calibration flag
    sample_idx = np.linspace(0, len(test_df) - 1, 5, dtype=int)
    for idx in sample_idx:
        pred_id = int(y_pred[idx])
        conf = float(np.max(y_prob[idx]))
        print(
            f"wid={test_df.iloc[idx].get('wid', idx)} | pred={FAULT_NAMES.get(pred_id, pred_id)} "
            f"| conf={conf:.3f} | is_calibratable={pred_id in CALIBRATABLE_CLASSES}"
        )


if __name__ == "__main__":
    main()