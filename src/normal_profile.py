"""Step 3: establish normal operating behaviour from attack-free (clean) windows (Linux).

Run:  python3 src/normal_profile.py        (needs data/frames/*.npz)  ->  data/normal_profile.json / .md

Clean frame = frame whose 100 ms window has no injected frame and is not adjacent to one, so
attack-induced delays do not pollute the timing statistics.
Per-100ms count statistics INCLUDE windows where the ID was absent (count 0).
Gaps left by removed windows are excluded from period / jitter / byte-step statistics.
"""
import json

import numpy as np

from common import ROOT, FRAMES, W, available_sources, clean_mask, duplicate_segments, frame_segments, load_frames


def clean_frames(name, skip_segs=(), only_segs=None):
    """Clean frames of one source. Duplicate recordings (skip_segs) are dropped; only_segs optionally
    restricts to given recording segments (used for hold-out evaluation)."""
    d = load_frames(name)
    ts, y = d["ts"], d["y"]
    wid = np.floor((ts - ts[0]) / W).astype(np.int64)
    seg = frame_segments(ts)
    m = clean_mask(ts, y) & ~np.isin(seg, list(skip_segs))
    if only_segs is not None:
        m &= np.isin(seg, list(only_segs))
    return ts[m], d["can_id"][m].astype(np.int64), d["dlc"][m], d["data"][m], wid[m]


def build_profile(only_segs=None, sources=None):
    """Profile from clean traffic of `sources` (default: all available recordings)."""
    dups = duplicate_segments()
    names = sources or available_sources()
    return _profile([clean_frames(n, dups[n], only_segs) for n in names])


def main():
    prof = build_profile()
    _write(prof)


def _profile(frame_sets):
    per = {}
    for ts, ids, dlc, data, wid in frame_sets:
        if len(ts) == 0:
            continue
        n_clean_windows = len(np.unique(wid))
        for i in np.unique(ids):
            m = ids == i
            dd = data[m].astype(np.int16)
            p = per.setdefault(int(i), {"dt": [], "delta": [], "dlc": [], "data": [], "n": 0, "wc": [], "zero_windows": 0})
            p["dt"].append(np.diff(ts[m])); p["delta"].append(np.abs(np.diff(dd, axis=0)))
            p["dlc"].append(dlc[m]); p["data"].append(data[m]); p["n"] += int(m.sum())
            _, c = np.unique(wid[m], return_counts=True)
            p["wc"].append(c); p["zero_windows"] += n_clean_windows - len(c)

    prof = {}
    for i, p in sorted(per.items()):
        dt_all = np.concatenate(p["dt"]); delta_all = np.vstack(p["delta"]) if p["delta"] else np.zeros((0, 8))
        data = np.vstack(p["data"]); dlc = np.concatenate(p["dlc"])
        med = float(np.median(dt_all)) if len(dt_all) else 0.0
        ok = (dt_all > 0) & (dt_all < 1.5 * med) if med > 0 else np.ones(len(dt_all), bool)
        dt, delta = dt_all[ok], delta_all[ok]
        wc = np.concatenate(p["wc"] + [np.zeros(p["zero_windows"])])
        dl = np.bincount(dlc, minlength=9)
        prof[hex(i)] = {
            "n_frames": p["n"],
            "period_ms": round(med * 1e3, 3),
            "period_p01_ms": round(float(np.percentile(dt, 1)) * 1e3, 3) if len(dt) else None,
            "period_p99_ms": round(float(np.percentile(dt, 99)) * 1e3, 3) if len(dt) else None,
            "jitter_std_ms": round(float(dt.std()) * 1e3, 3) if len(dt) else None,
            "dlc_allowed": [int(k) for k in np.flatnonzero(dl > 0.001 * dl.sum())],
            "byte_min": data.min(0).tolist(), "byte_max": data.max(0).tolist(),
            "byte_unique": [int(len(np.unique(data[:, j]))) for j in range(8)],
            "byte_mean_abs_step": [round(float(x), 3) for x in delta.mean(0)] if len(delta) else [0.0] * 8,
            "n_unique_payloads": int(len(np.unique(data, axis=0))),
            "win_count_mean": round(float(wc.mean()), 3), "win_count_std": round(float(wc.std()), 3),
            "win_count_p999": float(np.percentile(wc, 99.9)), "win_count_max": int(wc.max()),
        }
    return prof


def _write(prof):
    (ROOT / "data").mkdir(exist_ok=True)
    json.dump(prof, open(ROOT / "data" / "normal_profile.json", "w"), indent=1)
    with open(ROOT / "data" / "normal_profile.md", "w") as f:
        f.write("| ID | frames | period ms | jitter ms | p01-p99 ms | DLC | per-100ms count mean (max) | unique payloads |\n|---|---|---|---|---|---|---|---|\n")
        for k, v in prof.items():
            f.write(f"| {k} | {v['n_frames']} | {v['period_ms']} | {v['jitter_std_ms']} | {v['period_p01_ms']}-{v['period_p99_ms']} | {v['dlc_allowed']} | {v['win_count_mean']} ({v['win_count_max']}) | {v['n_unique_payloads']} |\n")
    print(open(ROOT / "data" / "normal_profile.md").read())


if __name__ == "__main__":
    main()
