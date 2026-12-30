"""Step 3: establish normal operating behaviour from attack-free (clean) windows.
Clean frame = frame whose 100 ms window contains no injected (T) frame, so delays caused by
attacks do not pollute the timing statistics. Output: data/normal_profile.json + normal_profile.md
Usage (Linux): python3 src/normal_profile.py
"""
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
W = 0.1

def clean_frames(name):
    d = np.load(ROOT / "data" / "frames" / f"{name}.npz")
    ts, y = d["ts"], d["y"]
    wid = np.floor((ts - ts[0]) / W).astype(np.int64)
    _, start = np.unique(wid, return_index=True)
    bad_w = np.add.reduceat(y.astype(np.int64), start) > 0
    # also drop the window before an attack starts and after it ends (transition delays)
    bad_w = bad_w | np.r_[bad_w[1:], False] | np.r_[False, bad_w[:-1]]
    m = ~np.repeat(bad_w, np.diff(np.r_[start, len(y)]))
    return ts[m], d["can_id"][m].astype(np.int64), d["dlc"][m], d["data"][m], wid[m]

def main():
    per = {}      # id -> lists
    win_counts = {}
    for name in ("dos", "fuzzy", "rpm", "gear"):
        ts, ids, dlc, data, wid = clean_frames(name)
        for i in np.unique(ids):
            m = ids == i
            t = ts[m]; dt = np.diff(t)
            p = per.setdefault(int(i), {"dt": [], "dlc": [], "data": [], "n": 0, "delta": []})
            p["dt"].append(dt); p["dlc"].append(dlc[m]); p["data"].append(data[m]); p["n"] += int(m.sum())
            p["delta"].append(np.abs(np.diff(data[m].astype(np.int16), axis=0)))
            u, c = np.unique(wid[m], return_counts=True)
            win_counts.setdefault(int(i), []).append(c)
    prof = {}
    for i, p in sorted(per.items()):
        dt = np.concatenate(p["dt"]); dlc = np.concatenate(p["dlc"]); data = np.vstack(p["data"])
        med = float(np.median(dt)) if len(dt) else 0.0
        dt = dt[(dt > 0) & (dt < 1.5 * med)] if med > 0 else dt   # drop gaps left by removed (attack) windows
        wc = np.concatenate(win_counts[i])
        dl = np.bincount(dlc, minlength=9)
        delta = np.vstack(p["delta"]); 
        prof[hex(i)] = {
            "n_frames": p["n"],
            "period_ms": round(med * 1e3, 3),
            "period_p01_ms": round(float(np.percentile(dt, 1)) * 1e3, 3) if len(dt) else None,
            "period_p99_ms": round(float(np.percentile(dt, 99)) * 1e3, 3) if len(dt) else None,
            "jitter_std_ms": round(float(dt.std()) * 1e3, 3) if len(dt) else None,
            "dlc_allowed": [int(k) for k in np.flatnonzero(dl > 0.001 * dl.sum())],
            "byte_min": data.min(0).tolist(), "byte_max": data.max(0).tolist(),
            "byte_unique": [int(len(np.unique(data[:, j]))) for j in range(8)],
            "byte_mean_abs_step": [round(float(x), 3) for x in delta.mean(0)] if len(delta) else [0] * 8,
            "n_unique_payloads": int(len(np.unique(data, axis=0))),
            "win_count_mean": round(float(wc.mean()), 3), "win_count_std": round(float(wc.std()), 3),
            "win_count_p999": float(np.percentile(wc, 99.9)), "win_count_max": int(wc.max()),
        }
    json.dump(prof, open(ROOT / "data" / "normal_profile.json", "w"), indent=1)
    with open(ROOT / "data" / "normal_profile.md", "w") as f:
        f.write("| ID | frames | period ms | jitter ms | p01-p99 ms | DLC | per-100ms count mean (max) | unique payloads |\n|---|---|---|---|---|---|---|---|\n")
        for k, v in prof.items():
            f.write(f"| {k} | {v['n_frames']} | {v['period_ms']} | {v['jitter_std_ms']} | {v['period_p01_ms']}-{v['period_p99_ms']} | {v['dlc_allowed']} | {v['win_count_mean']} ({v['win_count_max']}) | {v['n_unique_payloads']} |\n")
    print(open(ROOT / "data" / "normal_profile.md").read())

if __name__ == "__main__":
    main()
