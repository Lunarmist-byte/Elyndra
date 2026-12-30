"""Hybrid diagnostic engine (rules + Isolation Forest anomaly detector + gradient-boosting classifier)
for decoded vehicle signals (Project Elyndra, Member 2).

Corrected version. Changes vs. the original starter:
  * Only real signal columns are used as features (labels / timestamp / trace_id are ignored).
  * Window features are CAUSAL (no bfill / no future data) and are computed PER TRACE, so a window
    never straddles two traces. Warm-up rows are dropped, and for the classifier only "pure" windows
    (all rows in the window share one label) are used, so boundary windows do not carry wrong labels.
  * Anomaly threshold = quantile of healthy training scores (the old `contamination=0.03` forced
    ~3 % false alarms on healthy data by construction).
  * Fixed logic bug: "classifier says HEALTHY but anomaly detector flags it" is now ANOMALY_UNKNOWN,
    not "FAULT_DETECTED / HEALTHY".
  * Rules use the mean over a short window (sustained), plus a stuck-sensor rule.
  * Root-signal ranking uses z-scores against the healthy baseline (not raw magnitude).
  * Severity comes from a per-fault table; probabilities are calibrated when enough data exists.
  * XGBoost is used when installed, otherwise scikit-learn's HistGradientBoostingClassifier.
  * Not enough data in the buffer -> status "INSUFFICIENT_DATA" instead of garbage output.
  * `save()` / `load()` for packaging (joblib).
Linux, Python >= 3.10.  Run the self-test:  python3 src/diag_starter.py
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

try:  # optional dependency
    from xgboost import XGBClassifier
    HAS_XGBOOST = True
except ImportError:  # pragma: no cover
    XGBClassifier = None
    HAS_XGBOOST = False

META_COLUMNS = {"timestamp_s", "fault_label", "is_calibratable", "fault_severity", "trace_id"}

# Faults where ECU calibration/tuning can plausibly address the issue
CALIBRATABLE_FAULTS = {"FUEL_TRIM_DRIFT", "IDLE_TARGET_MISMATCH", "THROTTLE_RESPONSE_LAG"}

FAULT_SEVERITY = {
    "FUEL_TRIM_DRIFT": "MEDIUM",
    "MAP_SIGNAL_NOISE": "MEDIUM",
    "IDLE_TARGET_MISMATCH": "LOW",
    "THROTTLE_RESPONSE_LAG": "LOW",
    "MAP_SENSOR_BIAS": "HIGH",
    "THROTTLE_SENSOR_STUCK": "HIGH",
    "MAP_SENSOR_STUCK": "HIGH",
    "THERMAL_OVERHEAT": "HIGH",
}

PROBABLE_CAUSES = {
    "FUEL_TRIM_DRIFT": ["Fuel map / injector scaling offset", "Intake air leak or fuel pressure deviation"],
    "MAP_SENSOR_BIAS": ["MAP sensor offset or vacuum line leak", "Sensor supply voltage / ground fault"],
    "THROTTLE_SENSOR_STUCK": ["Throttle position sensor frozen or signal stale", "Wiring or connector fault"],
    "MAP_SENSOR_STUCK": ["MAP sensor frozen or signal stale", "Wiring or connector fault"],
    "MAP_SIGNAL_NOISE": ["Loose connector or damaged wiring", "Electrical interference on the sensor line"],
    "THERMAL_OVERHEAT": ["Coolant flow restriction / thermostat stuck closed", "Radiator fan or coolant sensor fault"],
}

TRIM_LIMIT_PCT = 22.0      # |STFT + LTFT| beyond this is a hard fault
OVERHEAT_C = 112.0
STUCK_RPM_STD_MIN = 5.0    # engine must be changing for "sensor frozen" to be meaningful


@dataclass
class DiagnosticReport:
    status: str  # "HEALTHY" | "ANOMALY_UNKNOWN" | "FAULT_DETECTED" | "INSUFFICIENT_DATA"
    fault_category: str
    is_calibratable: bool
    severity: str  # "NONE" | "LOW" | "MEDIUM" | "HIGH"
    confidence: float
    source: str  # "RULE" | "ML_PIPELINE" | "HEALTHY"
    probable_causes: list[str]
    supporting_evidence: dict[str, Any]


def signal_columns(df: pd.DataFrame) -> list[str]:
    """Numeric, non-metadata columns."""
    return [c for c in df.columns if c not in META_COLUMNS and pd.api.types.is_numeric_dtype(df[c])]


def extract_window_features(df: pd.DataFrame, window_size: int = 20, signal_cols: list[str] | None = None) -> pd.DataFrame:
    """Causal rolling-window features. The first window_size-1 rows are NaN (warm-up)."""
    cols = signal_cols if signal_cols is not None else signal_columns(df)
    frames = []
    for col in cols:
        s = df[col].astype(float)
        roll = s.rolling(window=window_size, min_periods=window_size)
        frames.append(pd.DataFrame({
            f"{col}__mean": roll.mean(),
            f"{col}__std": roll.std(),
            f"{col}__min": roll.min(),
            f"{col}__max": roll.max(),
            f"{col}__slope": (s - s.shift(window_size - 1)) / max(window_size - 1, 1),
        }, index=df.index))
    if "map_kpa" in cols and "throttle_pos" in cols:
        ratio = df["map_kpa"].astype(float) / (df["throttle_pos"].astype(float).abs() + 5.0)
        frames.append(pd.DataFrame({"map_throttle_ratio__mean": ratio.rolling(window_size, min_periods=window_size).mean()},
                                   index=df.index))
    if "stft_pct" in cols and "ltft_pct" in cols:
        trim = df["stft_pct"].astype(float) + df["ltft_pct"].astype(float)
        frames.append(pd.DataFrame({"trim_sum__mean": trim.rolling(window_size, min_periods=window_size).mean()},
                                   index=df.index))
    return pd.concat(frames, axis=1)


def rule_based_check(row: pd.Series, window: pd.DataFrame | None = None) -> DiagnosticReport | None:
    """Deterministic checks. `row` should be a sustained value (e.g. mean over the last few samples);
    `window` (optional) enables the stuck-sensor rule. Returns a report if triggered, else None."""
    ltft = float(row.get("ltft_pct", 0.0))
    stft = float(row.get("stft_pct", 0.0))
    rpm = float(row.get("engine_rpm", 0.0))
    coolant = float(row.get("coolant_c", 90.0))

    if abs(ltft + stft) > TRIM_LIMIT_PCT:
        return DiagnosticReport(
            "FAULT_DETECTED", "FUEL_TRIM_DRIFT", True, "MEDIUM", 0.85, "RULE",
            PROBABLE_CAUSES["FUEL_TRIM_DRIFT"],
            {"stft_pct": round(stft, 2), "ltft_pct": round(ltft, 2), "combined_trim_pct": round(stft + ltft, 2),
             "limit_pct": TRIM_LIMIT_PCT})

    if coolant > OVERHEAT_C:
        return DiagnosticReport(
            "FAULT_DETECTED", "THERMAL_OVERHEAT", False, "HIGH", 0.92, "RULE",
            PROBABLE_CAUSES["THERMAL_OVERHEAT"],
            {"coolant_c": round(coolant, 2), "engine_rpm": round(rpm, 1), "limit_c": OVERHEAT_C})

    if window is not None and "engine_rpm" in window.columns and len(window) >= 5:
        if float(window["engine_rpm"].std()) > STUCK_RPM_STD_MIN:
            for col, label in (("throttle_pos", "THROTTLE_SENSOR_STUCK"), ("map_kpa", "MAP_SENSOR_STUCK")):
                if col in window.columns and float(window[col].std()) < 1e-9:
                    return DiagnosticReport(
                        "FAULT_DETECTED", label, False, "HIGH", 0.80, "RULE", PROBABLE_CAUSES[label],
                        {"signal": col, "frozen_value": round(float(window[col].iloc[-1]), 3),
                         "samples_checked": int(len(window)),
                         "engine_rpm_std": round(float(window["engine_rpm"].std()), 1)})
    return None


class HybridDiagnosticEngine:
    def __init__(self, window_size: int = 20, alert_quantile: float = 0.995, min_confidence: float = 0.55,
                 rule_window: int = 10, calibrate: bool = True, random_state: int = 42):
        if not 0.5 < alert_quantile < 1.0:
            raise ValueError("alert_quantile must be in (0.5, 1)")
        self.window_size = window_size
        self.alert_quantile = alert_quantile
        self.min_confidence = min_confidence
        self.rule_window = rule_window
        self.calibrate = calibrate
        self.random_state = random_state
        self.anomaly_model = Pipeline([
            ("scaler", StandardScaler()),
            ("iso_forest", IsolationForest(n_estimators=150, contamination="auto", random_state=random_state)),
        ])
        self.classifier: Any = None
        self.classes_: list[str] = []
        self.feature_cols_: list[str] = []
        self.signal_cols_: list[str] = []
        self.anomaly_threshold_: float = float("inf")
        self.baseline_mean_: pd.Series | None = None
        self.baseline_std_: pd.Series | None = None

    # ------------------------------------------------------------------ training
    def _make_classifier(self, n_classes: int):
        if HAS_XGBOOST:
            return XGBClassifier(n_estimators=120, max_depth=4, learning_rate=0.08, subsample=0.8,
                                 colsample_bytree=0.8, eval_metric="mlogloss", random_state=self.random_state)
        return HistGradientBoostingClassifier(max_depth=4, learning_rate=0.08, max_iter=120,
                                              random_state=self.random_state)

    def _group_features(self, signals: pd.DataFrame, groups: pd.Series | None) -> pd.DataFrame:
        if groups is None:
            return extract_window_features(signals, self.window_size, self.signal_cols_)
        parts = [extract_window_features(signals.loc[idx], self.window_size, self.signal_cols_)
                 for _, idx in signals.groupby(groups.to_numpy()).groups.items()]
        return pd.concat(parts).reindex(signals.index)

    def fit(self, healthy_signals: pd.DataFrame, labeled_signals: pd.DataFrame, labels: pd.Series,
            groups: pd.Series | None = None, healthy_groups: pd.Series | None = None) -> None:
        """1. Isolation Forest on healthy data only.  2. Classifier on labelled healthy + faulty windows.
        `groups` / `healthy_groups` give a trace id per row so windows never cross traces."""
        if len(labels) != len(labeled_signals):
            raise ValueError("labels must be aligned with labeled_signals")
        labeled_signals = labeled_signals.reset_index(drop=True)
        healthy_signals = healthy_signals.reset_index(drop=True)
        labels = pd.Series(np.asarray(labels), name="label")
        groups = None if groups is None else pd.Series(np.asarray(groups))
        healthy_groups = None if healthy_groups is None else pd.Series(np.asarray(healthy_groups))

        self.signal_cols_ = signal_columns(healthy_signals)
        missing = [c for c in self.signal_cols_ if c not in labeled_signals.columns]
        if missing:
            raise ValueError(f"labeled_signals is missing columns {missing}")

        # --- anomaly detector
        hf = self._group_features(healthy_signals, healthy_groups).dropna()
        if len(hf) < 50:
            raise ValueError("not enough healthy windows to fit the anomaly detector (need >= 50)")
        self.feature_cols_ = list(hf.columns)
        self.anomaly_model.fit(hf)
        h_scores = -self.anomaly_model.score_samples(hf)
        self.anomaly_threshold_ = float(np.quantile(h_scores, self.alert_quantile))
        self.baseline_mean_ = hf.mean()
        self.baseline_std_ = hf.std().replace(0.0, 1e-6).fillna(1e-6)

        # --- classifier (pure windows only)
        feats = self._group_features(labeled_signals, groups)[self.feature_cols_]
        if "HEALTHY" not in set(labels):
            raise ValueError("labels must contain the class 'HEALTHY'")
        self.classes_ = sorted(labels.unique().tolist())
        idx = labels.map({c: i for i, c in enumerate(self.classes_)}).to_numpy()
        pure = np.zeros(len(labels), dtype=bool)
        grp_index = (groups.to_numpy() if groups is not None else np.zeros(len(labels), dtype=int))
        for g in np.unique(grp_index):
            pos = np.flatnonzero(grp_index == g)
            s = pd.Series(idx[pos].astype(float))
            r = s.rolling(self.window_size, min_periods=self.window_size)
            pure[pos] = (r.min() == r.max()).to_numpy()
        keep = pure & feats.notna().all(axis=1).to_numpy()
        X, y = feats[keep], idx[keep]
        present = np.unique(y)
        if len(present) < len(self.classes_):
            lost = [self.classes_[i] for i in range(len(self.classes_)) if i not in present]
            raise ValueError(f"no pure windows left for classes {lost}; use longer fault segments")
        counts = np.bincount(y)
        base = self._make_classifier(len(self.classes_))
        if self.calibrate and counts.min() >= 30:
            self.classifier = CalibratedClassifierCV(estimator=base, method="sigmoid", cv=3)
        else:
            self.classifier = base
        self.classifier.fit(X, y)

    # ------------------------------------------------------------------ inference
    def _top_deviating_signals(self, feat_row: pd.Series, top_n: int = 3) -> list[dict[str, float]]:
        """Rank base signals by their largest z-score (vs the healthy baseline) over their features."""
        z = ((feat_row - self.baseline_mean_) / self.baseline_std_).abs()
        per_signal: dict[str, float] = {}
        for name, val in z.items():
            base = name.split("__")[0]
            per_signal[base] = max(per_signal.get(base, 0.0), float(val))
        ranked = sorted(per_signal.items(), key=lambda kv: kv[1], reverse=True)[:top_n]
        return [{"signal": k, "z_score": round(v, 2)} for k, v in ranked]

    def diagnose_latest(self, recent_signals: pd.DataFrame) -> dict[str, Any]:
        """Real-time inference on the newest samples (a buffer of >= window_size rows)."""
        if not self.signal_cols_:
            raise RuntimeError("engine is not fitted")
        missing = [c for c in self.signal_cols_ if c not in recent_signals.columns]
        if missing:
            raise ValueError(f"input is missing signal columns {missing}")
        if len(recent_signals) < self.window_size:
            return asdict(DiagnosticReport(
                "INSUFFICIENT_DATA", "NONE", False, "NONE", 0.0, "ML_PIPELINE", [],
                {"samples_available": int(len(recent_signals)), "samples_needed": self.window_size}))

        buf = recent_signals[self.signal_cols_].tail(self.window_size)

        # Step 1: rules on a sustained value
        sustained = buf.tail(self.rule_window).mean()
        rule_hit = rule_based_check(sustained, window=buf)
        if rule_hit is not None:
            return asdict(rule_hit)

        # Step 2: features + anomaly score
        feats = extract_window_features(buf, self.window_size, self.signal_cols_)[self.feature_cols_].iloc[[-1]]
        anomaly_score = float(-self.anomaly_model.score_samples(feats)[0])
        is_anomaly = anomaly_score > self.anomaly_threshold_

        # Step 3: classification
        probs = self.classifier.predict_proba(feats)[0]
        best = int(np.argmax(probs))
        pred_class, pred_conf = self.classes_[best], float(probs[best])
        top = self._top_deviating_signals(feats.iloc[0])
        evidence = {
            "anomaly_score": round(anomaly_score, 4),
            "anomaly_threshold": round(self.anomaly_threshold_, 4),
            "top_deviating_signals": top,
            "class_probabilities": {c: round(float(p), 3) for c, p in zip(self.classes_, probs) if p >= 0.05},
        }

        if pred_class == "HEALTHY" and not is_anomaly:
            return asdict(DiagnosticReport("HEALTHY", "NONE", False, "NONE", round(pred_conf, 3), "HEALTHY", [], evidence))

        if pred_class == "HEALTHY" or pred_conf < self.min_confidence:
            # detector and classifier disagree, or the classifier is unsure -> do not guess a fault
            evidence["candidate_class"] = pred_class
            return asdict(DiagnosticReport(
                "ANOMALY_UNKNOWN", "UNCLASSIFIED_ANOMALY", False, "LOW", round(pred_conf, 3), "ML_PIPELINE",
                ["Unseen operating regime or gradual signal drift",
                 "Requires manual review / out-of-distribution check with Member 4"], evidence))

        is_cal = pred_class in CALIBRATABLE_FAULTS
        causes = list(PROBABLE_CAUSES.get(pred_class, [f"Pattern matched {pred_class}"]))
        causes.append("Verify against bench/ECU calibration limits" if is_cal else "Inspect hardware/sensor wiring")
        return asdict(DiagnosticReport(
            "FAULT_DETECTED", pred_class, is_cal, FAULT_SEVERITY.get(pred_class, "MEDIUM"),
            round(pred_conf, 3), "ML_PIPELINE", causes, evidence))

    # ------------------------------------------------------------------ packaging
    def save(self, path: str) -> None:
        joblib.dump(self, path)

    @staticmethod
    def load(path: str) -> "HybridDiagnosticEngine":
        return joblib.load(path)


# --- Self-test on synthetic data -------------------------------------------------------
if __name__ == "__main__":
    import tempfile, os
    from fault_injector import FAULT_MAKERS, build_labeled_dataset, make_healthy_trace
    # import our own module so the saved model unpickles from any process (not as '__main__')
    from diag_starter import HybridDiagnosticEngine

    print("classifier backend:", "xgboost" if HAS_XGBOOST else "sklearn HistGradientBoosting")
    signals, labels, trace_ids = build_labeled_dataset(n_traces_per_class=4, n_samples=300, seed=0)
    healthy_mask = (labels == "HEALTHY") & (trace_ids < 4)          # fully healthy traces only
    engine = HybridDiagnosticEngine(window_size=20)
    engine.fit(signals[healthy_mask], signals, labels, groups=trace_ids, healthy_groups=trace_ids[healthy_mask])

    ok = 0
    cases = [("HEALTHY", None)] + [(k, m) for k, m in FAULT_MAKERS.items()]
    print(f"\n{'expected':24s} {'status':16s} {'category':24s} {'conf':>6s} {'sev':>6s} source")
    for expected, maker in cases:
        base = make_healthy_trace(300, seed=9000 + len(expected))   # unseen seeds
        trace = base if maker is None else maker(base, start_idx=100)
        report = engine.diagnose_latest(trace.tail(40))
        cat = report["fault_category"] if report["status"] != "HEALTHY" else "HEALTHY"
        hit = (cat == expected) or (expected == "HEALTHY" and report["status"] == "HEALTHY")
        ok += hit
        print(f"{expected:24s} {report['status']:16s} {report['fault_category']:24s} {report['confidence']:6.2f} "
              f"{report['severity']:>6s} {report['source']}  {'OK' if hit else 'MISS'}")
    print(f"\n{ok}/{len(cases)} correct")

    short = engine.diagnose_latest(make_healthy_trace(10))
    print("short buffer ->", short["status"])
    p = os.path.join(tempfile.gettempdir(), "engine_test.joblib")
    engine.save(p)
    again = HybridDiagnosticEngine.load(p).diagnose_latest(make_healthy_trace(300, seed=1).tail(40))
    print("reloaded engine ->", again["status"])
