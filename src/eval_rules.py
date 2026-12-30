"""Step 4 evaluation: score the rule baseline on the HCRL windows (Linux).  Run: python3 src/eval_rules.py

Two settings
  HOLD-OUT : profile built ONLY from the attack-free recording (one copy); tested on the attack
             recordings (segment 0 of each file), i.e. different driving sessions than the profile.
  IN-SAMPLE: profile built from all clean traffic (what data/normal_profile.json holds); optimistic.
Window label: attack class of the file if the window contains any injected frame, else normal.
Writes reports/rule_baseline_metrics.json and .md
"""
import json

import numpy as np

from common import ROOT, FRAMES, W, available_sources, duplicate_segments, frame_segments, load_frames
from normal_profile import build_profile
from rules_can import CanRuleEngine, RuleConfig, CLASS_NAMES

CLASS_OF = {"dos": 1, "fuzzy": 2, "rpm": 3, "gear": 4}
ATTACK_FILES = ["dos", "fuzzy", "rpm", "gear"]
CONFIGS = {
    "recommended (R1-R5)": RuleConfig(),
    "with byte-range rule R6": RuleConfig(use_range=True),
    "ID/count/gap only (R1-R4)": RuleConfig(use_dlc=False),
    "ID/count only (R1-R3)": RuleConfig(use_dlc=False, use_gap=False),
}


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def run(profile, cfg_name_list, segs_filter):
    eng = CanRuleEngine(profile)
    dups = duplicate_segments()
    out = {c: {"y": [], "yfrac": [], "pred": [], "src": [], "hits": {}} for c in cfg_name_list}
    for n in ATTACK_FILES:
        d = load_frames(n)
        ts, ids, dlc, data, y = d["ts"], d["can_id"], d["dlc"], d["data"], d["y"]
        agg = eng.aggregate(ts, ids, dlc, data)
        start = agg["start"]
        nf = agg["n_frames"]
        yfrac = np.add.reduceat(y.astype(np.float64), start) / nf
        seg = frame_segments(ts)[start]
        keep = np.isin(seg, segs_filter(n)) & ~np.isin(seg, list(dups[n]))
        ycls = np.where(yfrac > 0, CLASS_OF[n], 0)
        for cname in cfg_name_list:
            pred, hits = eng.decide(agg, CONFIGS[cname])
            o = out[cname]
            o["y"].append(ycls[keep]); o["yfrac"].append(yfrac[keep]); o["pred"].append(pred[keep])
            o["src"].append(np.full(keep.sum(), n, dtype=object))
            for k, v in hits.items():
                o["hits"].setdefault(k, []).append(v[keep])
    for o in out.values():
        for k in ("y", "yfrac", "pred", "src"):
            o[k] = np.concatenate(o[k])
        o["hits"] = {k: np.concatenate(v) for k, v in o["hits"].items()}
    return out


def metrics(o):
    y, pred, yfrac = o["y"], o["pred"], o["yfrac"]
    att, flag = y > 0, pred > 0
    tp, fp, fn, tn = int((att & flag).sum()), int((~att & flag).sum()), int((att & ~flag).sum()), int((~att & ~flag).sum())
    p, r, f1 = prf(tp, fp, fn)
    m = {"windows": int(len(y)), "attack_windows": int(att.sum()), "normal_windows": int((~att).sum()),
         "binary": {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": p, "recall": r, "f1": f1,
                    "false_alarm_rate": fp / max(fp + tn, 1)}}
    # class assignment among detected attack windows + per-class recall
    per = {}
    for c in (1, 2, 3, 4):
        mc = y == c
        per[CLASS_NAMES[c]] = {"windows": int(mc.sum()), "detected": float((pred[mc] > 0).mean()) if mc.any() else None,
                               "correct_class": float((pred[mc] == c).mean()) if mc.any() else None}
    m["per_class"] = per
    conf = np.zeros((5, 6), int)
    for t in range(5):
        for q in range(6):
            conf[t, q] = int(((y == t) & (pred == q)).sum())
    m["confusion_true_x_pred(0..4 | 0..5)"] = conf.tolist()
    # macro F1 over 5 classes (pred 5 counts as wrong for every attack class, FP for none)
    f1s = []
    for c in range(5):
        tpc = int(((y == c) & (pred == c)).sum()); fpc = int(((y != c) & (pred == c)).sum()); fnc = int(((y == c) & (pred != c)).sum())
        f1s.append(prf(tpc, fpc, fnc)[2])
    m["macro_f1_5class"] = float(np.mean(f1s))
    # recall by injected share
    bins = [(0, 0.05), (0.05, 0.2), (0.2, 0.5), (0.5, 1.01)]
    m["recall_by_injected_share"] = {f"{a:.2f}-{min(b,1):.2f}": {"windows": int((att & (yfrac > a) & (yfrac <= b)).sum()),
                                     "recall": float((flag[att & (yfrac > a) & (yfrac <= b)]).mean()) if (att & (yfrac > a) & (yfrac <= b)).any() else None}
                                     for a, b in bins}
    m["rule_fire_rate"] = {k: {"on_attack": float(v[att].mean()), "on_normal": float(v[~att].mean())} for k, v in o["hits"].items()}
    m["false_alarms_by_file"] = {n: int(((~att) & flag & (o["src"] == n)).sum()) for n in ATTACK_FILES}
    return m


def write_md(res, path):
    L = ["# Step 4: rule-based baseline: results\n",
         "Window = 100 ms. Hold-out = profile from the attack-free recording only, tested on the attack recordings (segment 0).",
         "In-sample = profile from all clean traffic (optimistic, shown for reference).\n"]
    for setting, mm in res.items():
        L.append(f"## {setting}\n")
        L.append("| rule set | precision | recall | F1 | false-alarm rate | macro-F1 (5 class) |\n|---|---|---|---|---|---|")
        for cname, m in mm.items():
            b = m["binary"]
            L.append(f"| {cname} | {b['precision']:.4f} | {b['recall']:.4f} | {b['f1']:.4f} | {b['false_alarm_rate']:.4f} | {m['macro_f1_5class']:.4f} |")
        base = next(iter(mm.values()))
        L.append(f"\nWindows: {base['windows']} ({base['attack_windows']} attack, {base['normal_windows']} normal)\n")
        for cname in ("recommended (R1-R5)", "with byte-range rule R6"):
            m = mm[cname]
            L.append(f"### {setting} / {cname}\n")
            L.append("| class | windows | detected | correct class |\n|---|---|---|---|")
            for k, v in m["per_class"].items():
                L.append(f"| {k} | {v['windows']} | {v['detected']:.4f} | {v['correct_class']:.4f} |")
            L.append("\nRecall by share of injected frames in the window:\n")
            L.append("| injected share | windows | recall |\n|---|---|---|")
            for k, v in m["recall_by_injected_share"].items():
                L.append(f"| {k} | {v['windows']} | {'n/a' if v['recall'] is None else format(v['recall'], '.4f')} |")
            L.append("\nRule fire rate (share of windows where the rule fires):\n")
            L.append("| rule | on attack windows | on normal windows |\n|---|---|---|")
            for k, v in m["rule_fire_rate"].items():
                L.append(f"| {k} | {v['on_attack']:.4f} | {v['on_normal']:.4f} |")
            L.append(f"\nFalse alarms by file: {m['false_alarms_by_file']}\n")
    open(path, "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    names = list(CONFIGS)
    res = {}
    print("building hold-out profile (attack-free recording only) ...")
    prof_hold = build_profile(only_segs={1})
    res["HOLD-OUT"] = {c: metrics(o) for c, o in run(prof_hold, names, lambda n: [0]).items()}
    print("in-sample profile ...")
    prof_all = json.load(open(ROOT / "data" / "normal_profile.json"))
    res["IN-SAMPLE"] = {c: metrics(o) for c, o in run(prof_all, names, lambda n: [0, 1]).items()}
    (ROOT / "reports").mkdir(exist_ok=True)
    json.dump(res, open(ROOT / "reports" / "rule_baseline_metrics.json", "w"), indent=1)
    write_md(res, ROOT / "reports" / "rule_baseline_metrics.md")
    print(open(ROOT / "reports" / "rule_baseline_metrics.md").read())
