"""Step 5: train + evaluate anomaly detectors.   Run: python3 src/train_anomaly.py

Detectors learn from NORMAL windows only; the alarm threshold is the (1 - target_far) quantile of scores on
held-out normal windows (never attack data). Duplicate recordings are removed; capture-specific columns
(e.g. cnt_0x2b0) are excluded.

Protocol A  "single recording": train/threshold on the one attack-free recording (time-ordered 70/30),
            test on every window of the four attack recordings (segment 0).
Protocol B  "leave-one-recording-out": for each attack recording F, train/threshold on normal windows of
            the attack-free recording + the independent normal recording + the other three attack recordings
            (per source: time-ordered 70/30),
            test on all windows of F. Metrics are pooled over the four folds. This tests whether the
            threshold transfers to an unseen driving session, given normal data from several sessions.
            (Caveat: it needs windows known to be normal from several sessions.)
Final models are refit on all normal data (all sessions) and saved to models/.
Outputs: reports/anomaly_metrics.json/.md, models/anomaly_<name>.joblib, models/anomaly_best.joblib
"""
import json
import time

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from common import ROOT
from anomaly import AnomalyDetector, MODELS

FILES = ["dos", "fuzzy", "rpm", "gear"]
CLASS_NAMES = {1: "DOS_FLOODING", 2: "FUZZING_INJECTION", 3: "RPM_SPOOFING", 4: "GEAR_SPOOFING"}
TARGET_FAR = 0.01
SHARE_BINS = [(0, 0.05), (0.05, 0.2), (0.2, 0.5), (0.5, 1.01)]
DIST_BINS = [("1", 1, 1), ("2-5", 2, 5), ("6-30", 6, 30), (">30", 31, 10 ** 6)]


def load_windows():
    parts = {k: [] for k in ("X", "y", "yfrac", "seg", "dup", "t0", "src", "dist")}
    srcs = FILES + (["normal"] if (ROOT / "data" / "windows_normal.npz").exists() else [])   # independent normal recording
    for n in srcs:
        w = np.load(ROOT / "data" / f"windows_{n}.npz")
        names = list(map(str, w["names"]))
        y = w["y_cls"]
        pos, idx = np.arange(len(y)), np.flatnonzero(y > 0)           # distance (in windows) to nearest attack window
        if len(idx):
            j = np.searchsorted(idx, pos)
            left = np.where(j > 0, pos - idx[np.clip(j - 1, 0, len(idx) - 1)], 10 ** 6)
            right = np.where(j < len(idx), idx[np.clip(j, 0, len(idx) - 1)] - pos, 10 ** 6)
            dist = np.minimum(left, right)
        else:
            dist = np.full(len(y), 10 ** 6)
        for k, v in (("X", w["X"]), ("y", y), ("yfrac", w["y_frac"]), ("seg", w["seg"]), ("dup", w["dup"]), ("t0", w["t0"]),
                     ("src", np.full(len(y), n, dtype=object)), ("dist", dist)):
            parts[k].append(v)
    return {k: np.concatenate(v) for k, v in parts.items()}, names


def evaluate(det, D, test, names):
    X, y, yfrac, src, dist = (D[k][test] for k in ("X", "y", "yfrac", "src", "dist"))
    t = time.perf_counter(); s = det.score(X); dt = time.perf_counter() - t
    att = y > 0
    flag = s > det.threshold_
    m = {"n": int(len(y)), "n_attack": int(att.sum()), "roc_auc": float(roc_auc_score(att, s)),
         "pr_auc": float(average_precision_score(att, s)), "threshold": det.threshold_,
         "tp": int((att & flag).sum()), "fp": int((~att & flag).sum()), "fn": int((att & ~flag).sum()), "tn": int((~att & ~flag).sum()),
         "ms_per_window_scoring": 1e3 * dt / len(X)}
    sn = np.sort(s[~att])
    m["recall_at_far"] = {f"{far:.3f}": float((s[att] > sn[int((1 - far) * (len(sn) - 1))]).mean()) for far in (0.001, 0.01, 0.05)}
    m["per_class"] = {CLASS_NAMES[c]: {"windows": int((y == c).sum()), "detected": int(flag[y == c].sum()),
                                       "auc_vs_normal": float(roc_auc_score(np.r_[np.zeros((~att).sum()), np.ones((y == c).sum())], np.r_[s[~att], s[y == c]])) if (y == c).any() else None}
                      for c in CLASS_NAMES}
    m["by_injected_share"] = {f"{a:.2f}-{min(b, 1):.2f}": {"windows": int((att & (yfrac > a) & (yfrac <= b)).sum()),
                              "detected": int(flag[att & (yfrac > a) & (yfrac <= b)].sum())} for a, b in SHARE_BINS}
    m["far_by_distance_to_attack"] = {lab: {"windows": int((~att & (dist >= lo) & (dist <= hi)).sum()),
                                            "false_alarms": int(flag[~att & (dist >= lo) & (dist <= hi)].sum())} for lab, lo, hi in DIST_BINS}
    m["false_alarms_by_file"] = {n: int((~att & flag & (src == n)).sum()) for n in FILES}
    return m


def pool(folds):
    """Pool per-fold metrics: counts are summed, AUC / PR-AUC / recall@FAR are averaged over folds."""
    tp, fp, fn, tn = (sum(f[k] for f in folds) for k in ("tp", "fp", "fn", "tn"))
    p, r = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
    out = {"folds": len(folds), "precision": p, "recall": r, "f1": 2 * p * r / max(p + r, 1e-12), "false_alarm_rate": fp / max(fp + tn, 1),
           "tp": tp, "fp": fp, "fn": fn, "tn": tn,
           "roc_auc": float(np.mean([f["roc_auc"] for f in folds])), "pr_auc": float(np.mean([f["pr_auc"] for f in folds])),
           "recall_at_far": {k: float(np.mean([f["recall_at_far"][k] for f in folds])) for k in folds[0]["recall_at_far"]},
           "ms_per_window_scoring": float(np.mean([f["ms_per_window_scoring"] for f in folds]))}
    out["per_class"] = {}
    for c in CLASS_NAMES.values():
        w = sum(f["per_class"][c]["windows"] for f in folds); d = sum(f["per_class"][c]["detected"] for f in folds)
        aucs = [f["per_class"][c]["auc_vs_normal"] for f in folds if f["per_class"][c]["auc_vs_normal"] is not None]
        out["per_class"][c] = {"windows": w, "recall": d / max(w, 1), "auc_vs_normal": float(np.mean(aucs)) if aucs else None}
    out["by_injected_share"] = {b: {"windows": sum(f["by_injected_share"][b]["windows"] for f in folds),
                                    "recall": sum(f["by_injected_share"][b]["detected"] for f in folds) / max(sum(f["by_injected_share"][b]["windows"] for f in folds), 1)}
                                for b in folds[0]["by_injected_share"]}
    out["far_by_distance_to_attack"] = {b: {"windows": sum(f["far_by_distance_to_attack"][b]["windows"] for f in folds),
                                            "far": sum(f["far_by_distance_to_attack"][b]["false_alarms"] for f in folds) / max(sum(f["far_by_distance_to_attack"][b]["windows"] for f in folds), 1)}
                                        for b in folds[0]["far_by_distance_to_attack"]}
    out["false_alarms_by_file"] = {n: sum(f["false_alarms_by_file"][n] for f in folds) for n in FILES}
    return out


def split_time(D, idx, frac=0.7):
    idx = idx[np.argsort(D["t0"][idx])]
    cut = int(frac * len(idx))
    return idx[:cut], idx[cut:]


def normal_pool(D, sources, include_attack_free=True):
    """(train_idx, val_idx): per source, time-ordered 70/30 split of normal windows."""
    tr, va = [], []
    if include_attack_free:
        a, b = split_time(D, np.flatnonzero((D["seg"] == 1) & (D["y"] == 0) & ~D["dup"]))
        tr.append(a); va.append(b)
    for n in sources:
        a, b = split_time(D, np.flatnonzero((D["src"] == n) & (D["seg"] == 0) & (D["y"] == 0)))
        tr.append(a); va.append(b)
    return np.concatenate(tr), np.concatenate(va)


def write_md(res, setup, path):
    L = ["# Step 5: anomaly detection: results\n",
         f"Detectors are trained on normal windows only; alarm threshold = {1 - TARGET_FAR:.0%} quantile of held-out normal scores "
         f"(target false-alarm rate {TARGET_FAR:.0%}). {setup['n_features']} features (capture-specific columns excluded).\n"]
    ref_path = ROOT / "reports" / "rule_baseline_metrics.json"
    if ref_path.exists():
        try:
            b = json.load(open(ref_path))["HOLD-OUT"]["recommended (R1-R5)"]["binary"]
            L.append(f"Reference, step-4 rule baseline (hold-out): precision {b['precision']:.4f}, recall {b['recall']:.4f}, "
                     f"F1 {b['f1']:.4f}, false-alarm rate {b['false_alarm_rate']:.4f}.\n")
        except (KeyError, TypeError, ValueError):
            pass
    for proto, title in (("A", "Protocol A: train and calibrate on the single attack-free recording"),
                         ("B", "Protocol B: leave-one-recording-out (calibrated on other sessions, tested on an unseen one)")):
        L.append(f"## {title}\n")
        L.append("| model | ROC-AUC | PR-AUC | precision | recall | F1 | false-alarm rate | recall @1% FAR | ms / window |\n|---|---|---|---|---|---|---|---|---|")
        for k, m in res[proto].items():
            L.append(f"| {k} | {m['roc_auc']:.4f} | {m['pr_auc']:.4f} | {m['precision']:.4f} | {m['recall']:.4f} | {m['f1']:.4f} | "
                     f"{m['false_alarm_rate']:.4f} | {m['recall_at_far']['0.010']:.4f} | {m['ms_per_window_scoring']:.4f} |")
        L.append("")
    best = setup["best"]
    L.append(f"Best model (Protocol B mean PR-AUC): **{best}**\n")
    for proto in ("A", "B"):
        m = res[proto][best]
        L.append(f"## Detail: {best}, protocol {proto}\n")
        L.append("| class | windows | recall at alarm threshold | AUC vs normal |\n|---|---|---|---|")
        for c, v in m["per_class"].items():
            L.append(f"| {c} | {v['windows']} | {v['recall']:.4f} | {v['auc_vs_normal']:.4f} |")
        L.append("\n| injected share | windows | recall |\n|---|---|---|")
        for b, v in m["by_injected_share"].items():
            L.append(f"| {b} | {v['windows']} | {v['recall']:.4f} |")
        L.append("\nFalse-alarm rate on normal windows by distance (in windows) to the nearest attack window:\n")
        L.append("| distance | windows | false-alarm rate |\n|---|---|---|")
        for b, v in m["far_by_distance_to_attack"].items():
            L.append(f"| {b} | {v['windows']} | {v['far']:.4f} |")
        L.append(f"\nFalse alarms by file: {m['false_alarms_by_file']}\n")
    open(path, "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    D, names = load_windows()
    NORMAL_SRC = ["normal"] if (D["src"] == "normal").any() else []
    exclude = json.load(open(ROOT / "data" / "capture_specific_features.json"))
    (ROOT / "models").mkdir(exist_ok=True)
    res = {"A": {}, "B": {}}
    # ---------- protocol A
    trA, vaA = normal_pool(D, [])
    testA = (D["seg"] == 0) & ~D["dup"] & (D["src"] != "normal")
    assert not np.isin(np.flatnonzero(testA), np.r_[trA, vaA]).any()
    print(f"A: train {len(trA)}, val {len(vaA)}, test {int(testA.sum())}")
    for name in MODELS:
        det = AnomalyDetector(name).fit(D["X"][trA], D["X"][vaA], names, TARGET_FAR, exclude)
        res["A"][name] = pool([evaluate(det, D, testA, names)])
    # ---------- protocol B (leave one recording out)
    for name in MODELS:
        folds = []
        for f in FILES:
            tr, va = normal_pool(D, [n for n in FILES if n != f] + NORMAL_SRC)
            test = (D["src"] == f) & (D["seg"] == 0)
            assert not np.isin(np.flatnonzero(test), np.r_[tr, va]).any()
            det = AnomalyDetector(name).fit(D["X"][tr], D["X"][va], names, TARGET_FAR, exclude)
            folds.append(evaluate(det, D, test, names))
        res["B"][name] = pool(folds)
        res["B"][name]["fold_far"] = {f: (fo["fp"] / max(fo["fp"] + fo["tn"], 1)) for f, fo in zip(FILES, folds)}
        res["B"][name]["fold_recall"] = {f: (fo["tp"] / max(fo["tp"] + fo["fn"], 1)) for f, fo in zip(FILES, folds)}
    for name in MODELS:
        a, b = res["A"][name], res["B"][name]
        print(f"{name:12s} A: AUC {a['roc_auc']:.4f} R {a['recall']:.4f} FAR {a['false_alarm_rate']:.4f} | B: AUC {b['roc_auc']:.4f} PR {b['pr_auc']:.4f} "
              f"R {b['recall']:.4f} FAR {b['false_alarm_rate']:.4f} fold FAR { {k: round(v, 3) for k, v in b['fold_far'].items()} }")
    best = max(MODELS, key=lambda k: res["B"][k]["pr_auc"])
    # ---------- final models: refit on all normal data (all sessions)
    trF, vaF = normal_pool(D, FILES + NORMAL_SRC)
    for name in MODELS:
        AnomalyDetector(name).fit(D["X"][trF], D["X"][vaF], names, TARGET_FAR, exclude).save(ROOT / "models" / f"anomaly_{name}.joblib")
    AnomalyDetector.load(ROOT / "models" / f"anomaly_{best}.joblib").save(ROOT / "models" / "anomaly_best.joblib")
    setup = {"best": best, "n_features": len(AnomalyDetector.select_columns(names, exclude)), "excluded_features": exclude,
             "target_far": TARGET_FAR, "final_train_windows": int(len(trF)), "final_val_windows": int(len(vaF))}
    (ROOT / "reports").mkdir(exist_ok=True)
    json.dump({"setup": setup, **res}, open(ROOT / "reports" / "anomaly_metrics.json", "w"), indent=1)
    write_md(res, setup, ROOT / "reports" / "anomaly_metrics.md")
    print("best:", best)
