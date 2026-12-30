"""Synthetic fault injection for decoded vehicle signals (Project Elyndra, Member 2).

Corrected version. Changes vs. the original:
  * Unknown columns / curves raise an error instead of silently doing nothing.
  * Drift faults are only labelled once the drift is large enough to matter (`label_delay`),
    so the first rows of a ramp (offset ~0) are not labelled as faulty.
  * A physically coupled healthy trace generator (`make_healthy_trace`): throttle -> rpm, MAP.
  * Added THERMAL_OVERHEAT preset (the diagnostic rules already know this fault).
  * `build_labeled_dataset` returns signals + labels + trace ids so that window features can be
    computed per trace (no windows straddling two traces).
Runs on Linux, Python >= 3.10, needs numpy + pandas only.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

SIGNAL_COLUMNS = ["engine_rpm", "throttle_pos", "map_kpa", "stft_pct", "ltft_pct", "coolant_c"]
META_COLUMNS = ["timestamp_s", "fault_label", "is_calibratable", "fault_severity", "trace_id"]


@dataclass
class FaultInjectionConfig:
    fault_label: str
    is_calibratable: bool
    start_idx: int
    end_idx: int | None = None  # None means through the end of the trace
    severity: str = "MEDIUM"
    label_delay: int = 0        # rows after start_idx before the label switches on (for slow drifts)


def _resolve_slice(n_rows: int, start_idx: int, end_idx: int | None) -> tuple[int, int]:
    start = max(0, min(start_idx, n_rows))
    end = n_rows if end_idx is None else max(start, min(end_idx, n_rows))
    return start, end


def _check_column(df: pd.DataFrame, column: str) -> None:
    if column not in df.columns:
        raise KeyError(f"column '{column}' not in dataframe (have: {list(df.columns)})")


def inject_drift(
    df: pd.DataFrame,
    column: str,
    start_idx: int,
    end_idx: int | None = None,
    final_offset: float = 15.0,
    curve: str = "linear",
    clip_min: float | None = None,
    clip_max: float | None = None,
) -> pd.Series:
    """Ramp a signal offset from 0 up to `final_offset` over [start_idx, end_idx).
    After end_idx the offset stays at `final_offset` (a drift does not snap back)."""
    _check_column(df, column)
    if curve not in ("linear", "quadratic", "sqrt"):
        raise ValueError(f"unknown curve '{curve}' (use linear, quadratic or sqrt)")
    series = df[column].astype(float).copy()
    start, end = _resolve_slice(len(series), start_idx, end_idx)
    length = end - start
    if length <= 0:
        return series

    progress = np.linspace(0.0, 1.0, length, endpoint=False)
    ramp = progress ** 2 if curve == "quadratic" else np.sqrt(progress) if curve == "sqrt" else progress

    values = series.to_numpy().copy()
    values[start:end] += final_offset * ramp
    values[end:] += final_offset
    series = pd.Series(values, index=series.index, name=series.name)
    if clip_min is not None or clip_max is not None:
        series = series.clip(lower=clip_min, upper=clip_max)
    return series


def inject_bias(
    df: pd.DataFrame,
    column: str,
    start_idx: int,
    end_idx: int | None = None,
    bias_value: float = -18.0,
    clip_min: float | None = None,
    clip_max: float | None = None,
) -> pd.Series:
    """Add a constant step offset (`bias_value`) over [start_idx, end_idx)."""
    _check_column(df, column)
    series = df[column].astype(float).copy()
    start, end = _resolve_slice(len(series), start_idx, end_idx)
    if end <= start:
        return series
    values = series.to_numpy().copy()
    values[start:end] += bias_value
    series = pd.Series(values, index=series.index, name=series.name)
    if clip_min is not None or clip_max is not None:
        series = series.clip(lower=clip_min, upper=clip_max)
    return series


def inject_noise(
    df: pd.DataFrame,
    column: str,
    start_idx: int,
    end_idx: int | None = None,
    sigma: float = 4.5,
    seed: int | None = 42,
    clip_min: float | None = None,
    clip_max: float | None = None,
) -> pd.Series:
    """Add zero-mean Gaussian noise (`sigma`) over [start_idx, end_idx)."""
    _check_column(df, column)
    rng = np.random.default_rng(seed)
    series = df[column].astype(float).copy()
    start, end = _resolve_slice(len(series), start_idx, end_idx)
    if end <= start:
        return series
    values = series.to_numpy().copy()
    values[start:end] += rng.normal(0.0, sigma, size=end - start)
    series = pd.Series(values, index=series.index, name=series.name)
    if clip_min is not None or clip_max is not None:
        series = series.clip(lower=clip_min, upper=clip_max)
    return series


def inject_stuck_value(
    df: pd.DataFrame,
    column: str,
    start_idx: int,
    end_idx: int | None = None,
    freeze_value: float | None = None,
) -> pd.Series:
    """Freeze a signal at a constant value over [start_idx, end_idx).
    If `freeze_value` is None, hold the value right before `start_idx`."""
    _check_column(df, column)
    series = df[column].astype(float).copy()
    start, end = _resolve_slice(len(series), start_idx, end_idx)
    if end <= start:
        return series
    if freeze_value is None:
        freeze_value = float(series.iloc[max(0, start - 1)])
    values = series.to_numpy().copy()
    values[start:end] = float(freeze_value)
    return pd.Series(values, index=series.index, name=series.name)


def apply_fault_trace(
    healthy_df: pd.DataFrame,
    config: FaultInjectionConfig,
    transformations: dict[str, Callable[[pd.DataFrame], pd.Series]],
    label_col: str = "fault_label",
    calibratable_col: str = "is_calibratable",
    severity_col: str = "fault_severity",
) -> pd.DataFrame:
    """Apply column transformations to a healthy trace and label the affected rows.
    Rows outside the labelled range stay 'HEALTHY' / is_calibratable=False / severity 'NONE'."""
    out = healthy_df.copy()
    n = len(out)
    start, end = _resolve_slice(n, config.start_idx + config.label_delay, config.end_idx)

    out[label_col] = "HEALTHY"
    out[calibratable_col] = False
    out[severity_col] = "NONE"

    for col, fn in transformations.items():
        _check_column(out, col)
        out[col] = fn(out)

    if end > start:
        out.iloc[start:end, out.columns.get_loc(label_col)] = config.fault_label
        out.iloc[start:end, out.columns.get_loc(calibratable_col)] = config.is_calibratable
        out.iloc[start:end, out.columns.get_loc(severity_col)] = config.severity
    return out


# --------------------------------------------------------------------------------------
# Healthy trace generator (coupled signals, so cross-signal relationships exist)
# --------------------------------------------------------------------------------------
def make_healthy_trace(n: int = 300, seed: int = 42, dt_s: float = 0.1) -> pd.DataFrame:
    """Healthy decoded signals. Throttle is a smooth AR(1) process; RPM and MAP follow throttle."""
    rng = np.random.default_rng(seed)
    throttle = np.empty(n)
    throttle[0] = 25.0
    for i in range(1, n):
        throttle[i] = 25.0 + 0.9 * (throttle[i - 1] - 25.0) + rng.normal(0, 3.0)
    throttle = throttle.clip(0, 100)
    rpm = (900.0 + 45.0 * throttle + rng.normal(0, 60, n)).clip(750, 6500)
    map_kpa = (30.0 + 0.7 * throttle + rng.normal(0, 1.5, n)).clip(15, 110)
    return pd.DataFrame(
        {
            "timestamp_s": np.arange(n) * dt_s,
            "engine_rpm": rpm,
            "throttle_pos": throttle,
            "map_kpa": map_kpa,
            "stft_pct": rng.normal(0.4, 1.2, n),
            "ltft_pct": rng.normal(1.0, 0.8, n),
            "coolant_c": rng.normal(89.0, 0.4, n),
        }
    )


# --------------------------------------------------------------------------------------
# Fault presets
# --------------------------------------------------------------------------------------
def make_fuel_trim_drift_trace(healthy_df: pd.DataFrame, start_idx: int = 100, seed: int = 101) -> pd.DataFrame:
    """Calibratable: gradual lean trim drift while throttle/MAP stay steady."""
    ramp_len = max(len(healthy_df) - start_idx, 1)
    cfg = FaultInjectionConfig("FUEL_TRIM_DRIFT", True, start_idx, severity="MEDIUM",
                               label_delay=int(0.25 * ramp_len))  # label once offset >= ~25% of 15
    return apply_fault_trace(
        healthy_df, cfg,
        {
            "ltft_pct": lambda d: inject_drift(d, "ltft_pct", start_idx, final_offset=15.0, clip_min=-35, clip_max=35),
            "stft_pct": lambda d: inject_noise(d, "stft_pct", start_idx, sigma=2.2, seed=seed, clip_min=-25, clip_max=25),
        },
    )


def make_map_sensor_bias_trace(healthy_df: pd.DataFrame, start_idx: int = 100) -> pd.DataFrame:
    """Non-calibratable: negative MAP bias."""
    cfg = FaultInjectionConfig("MAP_SENSOR_BIAS", False, start_idx, severity="HIGH")
    return apply_fault_trace(
        healthy_df, cfg,
        {"map_kpa": lambda d: inject_bias(d, "map_kpa", start_idx, bias_value=-18.0, clip_min=10.0, clip_max=250.0)},
    )


def make_stuck_throttle_trace(healthy_df: pd.DataFrame, start_idx: int = 100) -> pd.DataFrame:
    """Non-calibratable: throttle reading freezes mid-run."""
    cfg = FaultInjectionConfig("THROTTLE_SENSOR_STUCK", False, start_idx, severity="HIGH")
    return apply_fault_trace(
        healthy_df, cfg,
        {"throttle_pos": lambda d: inject_stuck_value(d, "throttle_pos", start_idx, freeze_value=None)},
    )


def make_noisy_sensor_trace(healthy_df: pd.DataFrame, start_idx: int = 100, seed: int = 202) -> pd.DataFrame:
    """Non-calibratable: high-variance noise on the MAP sensor."""
    cfg = FaultInjectionConfig("MAP_SIGNAL_NOISE", False, start_idx, severity="MEDIUM")
    return apply_fault_trace(
        healthy_df, cfg,
        {"map_kpa": lambda d: inject_noise(d, "map_kpa", start_idx, sigma=9.5, seed=seed, clip_min=10.0, clip_max=250.0)},
    )


def make_thermal_overheat_trace(healthy_df: pd.DataFrame, start_idx: int = 100) -> pd.DataFrame:
    """Non-calibratable: coolant temperature climbs past the overheat limit."""
    ramp_len = max(len(healthy_df) - start_idx, 1)
    cfg = FaultInjectionConfig("THERMAL_OVERHEAT", False, start_idx, severity="HIGH",
                               label_delay=int(0.25 * ramp_len))
    return apply_fault_trace(
        healthy_df, cfg,
        {"coolant_c": lambda d: inject_drift(d, "coolant_c", start_idx, final_offset=30.0, clip_max=150.0)},
    )


FAULT_MAKERS = {
    "FUEL_TRIM_DRIFT": make_fuel_trim_drift_trace,
    "MAP_SENSOR_BIAS": make_map_sensor_bias_trace,
    "THROTTLE_SENSOR_STUCK": make_stuck_throttle_trace,
    "MAP_SIGNAL_NOISE": make_noisy_sensor_trace,
    "THERMAL_OVERHEAT": make_thermal_overheat_trace,
}


def build_labeled_dataset(
    n_traces_per_class: int = 4, n_samples: int = 300, start_idx: int = 100, seed: int = 0
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Generate healthy + faulty traces. Returns (signals, labels, trace_ids), all index-aligned.
    `signals` contains only SIGNAL_COLUMNS; compute window features per trace_id."""
    frames, tid = [], 0
    for k in range(n_traces_per_class):  # fully healthy traces
        frames.append(make_healthy_trace(n_samples, seed=seed + 1000 + k).assign(trace_id=tid, fault_label="HEALTHY"))
        tid += 1
    for j, (label, maker) in enumerate(FAULT_MAKERS.items()):
        for k in range(n_traces_per_class):
            base = make_healthy_trace(n_samples, seed=seed + 100 * (j + 1) + k)
            frames.append(maker(base, start_idx=start_idx).assign(trace_id=tid))
            tid += 1
    full = pd.concat(frames, ignore_index=True)
    return full[SIGNAL_COLUMNS].copy(), full["fault_label"].copy(), full["trace_id"].copy()


if __name__ == "__main__":
    base_df = make_healthy_trace(300, seed=42)
    drift_df = make_fuel_trim_drift_trace(base_df, start_idx=100)
    stuck_df = make_stuck_throttle_trace(base_df, start_idx=100)

    print("Fuel trim drift label counts:")
    print(drift_df["fault_label"].value_counts())
    print("\nLTFT before (idx 99) vs after drift (idx 299):",
          round(drift_df.loc[99, "ltft_pct"], 2), "->", round(drift_df.loc[299, "ltft_pct"], 2))
    print("Stuck throttle unique values in [100:110]:", stuck_df.loc[100:109, "throttle_pos"].unique())
