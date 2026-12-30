"""Write example diagnostic reports from real windows (one per attack class + one normal) and check that the
single-window (real-time) path agrees with the batch path.  Run: python3 src/make_sample_reports.py"""
import json

import numpy as np

from common import ROOT, FRAMES, frame_segments, load_frames
from rules_can import CanRuleEngine, CLASS_NAMES
from anomaly import AnomalyDetector

eng = CanRuleEngine(ROOT / "data" / "normal_profile.json")
samples, agree, total = {}, 0, 0
for n, cls in (("dos", 1), ("fuzzy", 2), ("rpm", 3), ("gear", 4)):
    d = load_frames(n)
    ts, ids, dlc, data, y = (d[k] for k in ("ts", "can_id", "dlc", "data", "y"))
    agg = eng.aggregate(ts, ids, dlc, data)
    pred, _ = eng.decide(agg)
    st, nf = agg["start"], agg["n_frames"]
    yf = np.add.reduceat(y.astype(float), st) / nf
    seg = frame_segments(ts)[st]
    for w in np.random.default_rng(0).choice(np.flatnonzero(seg == 0), 400, replace=False):
        s, e = st[w], st[w] + nf[w]
        r = eng.diagnose_window(ts[s:e], ids[s:e], dlc[s:e], data[s:e])
        want = "HEALTHY" if pred[w] == 0 else CLASS_NAMES[pred[w]]
        total += 1; agree += (r["status"] == "HEALTHY") if pred[w] == 0 else (r["fault_category"] == want)
    def rep(w):
        s, e = st[w], st[w] + nf[w]
        return eng.diagnose_window(ts[s:e], ids[s:e], dlc[s:e], data[s:e])
    samples[f"{n}_attack_window"] = rep(np.flatnonzero((seg == 0) & (yf > 0.3) & (pred == cls))[50])
    if n == "dos":
        samples["normal_window"] = rep(np.flatnonzero((seg == 0) & (yf == 0) & (pred == 0))[100])
(ROOT / "reports").mkdir(exist_ok=True)
json.dump(samples, open(ROOT / "reports" / "sample_reports.json", "w"), indent=1)
print(f"single-window vs batch agreement: {agree}/{total}; wrote reports/sample_reports.json")

# ---- anomaly-detector reports (final model, window features)
best = ROOT / "models" / "anomaly_best.joblib"
if best.exists():
    det = AnomalyDetector.load(best)
    out = {}
    for n in ("dos", "fuzzy", "rpm", "gear"):
        w = np.load(ROOT / "data" / f"windows_{n}.npz")
        i = np.flatnonzero((w["seg"] == 0) & (w["y_frac"] > 0.3))[100]
        out[f"{n}_attack_window"] = det.diagnose(w["X"][i])
        if n == "dos":
            j = np.flatnonzero((w["seg"] == 1) & (w["y_cls"] == 0))[10]
            out["normal_window"] = det.diagnose(w["X"][j])
    json.dump(out, open(ROOT / "reports" / "sample_anomaly_reports.json", "w"), indent=1)
    print("wrote reports/sample_anomaly_reports.json:", {k: v["status"] for k, v in out.items()})
