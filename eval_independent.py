"""Independent-session test using the raw normal_run_data recording (a different drive than the attack files).
Run: python3 src/eval_independent.py   ->  reports/independent_normal_eval.json / .md
  C  train/calibrate on the independent normal recording only; test on the four attack recordings (segment 0).
  D  models trained on attack-recording normals only (the shipped models); false-alarm rate on the independent normal recording.
Applies to the rule baseline (profile from the independent recording) and to the anomaly detectors.
"""
import json

import numpy as np

from common import ROOT, FRAMES, load_frames
from normal_profile import build_profile
from eval_rules import run, metrics as rule_metrics
from rules_can import CanRuleEngine, RuleConfig
from anomaly import AnomalyDetector, MODELS
from train_anomaly import load_windows, evaluate, pool, normal_pool, FILES, TARGET_FAR

CFG = "recommended (R1-R5)"


def rule_far_on_normal(profile):
    d = load_frames("normal")
    eng = CanRuleEngine(profile, RuleConfig())
    agg, pred, hits = eng.evaluate_frames(d["ts"], d["can_id"], d["dlc"], d["data"])
    return {"windows": int(len(pred)), "false_alarm_rate": float((pred > 0).mean()),
            "rule_fire_rate": {k: float(v.mean()) for k, v in hits.items()}}


if __name__ == "__main__":
    out = {"rules": {}, "anomaly": {}}
    # ---- rules
    prof_normal = build_profile(sources=["normal"])
    m = rule_metrics(run(prof_normal, [CFG], lambda n: [0])[CFG])
    out["rules"]["C_profile_from_independent_normal"] = {k: m["binary"][k] for k in ("precision", "recall", "f1", "false_alarm_rate")}
    out["rules"]["C_profile_from_independent_normal"]["false_alarms_by_file"] = m["false_alarms_by_file"]
    out["rules"]["D_far_on_independent_normal"] = {
        "profile_from_attack_free_tail": rule_far_on_normal(build_profile(only_segs={1}, sources=["dos"])),
        "profile_from_all_attack_recordings": rule_far_on_normal(build_profile(sources=["dos", "fuzzy", "rpm", "gear"]))}
    # ---- anomaly detectors
    D, names = load_windows()
    exclude = json.load(open(ROOT / "data" / "capture_specific_features.json"))
    wn = np.load(ROOT / "data" / "windows_normal.npz")
    order = np.argsort(wn["t0"]); cut = int(0.7 * len(order))
    Xn_tr, Xn_va = wn["X"][order[:cut]], wn["X"][order[cut:]]
    test = (D["seg"] == 0) & ~D["dup"] & (D["src"] != "normal")
    trD, vaD = normal_pool(D, FILES)   # attack-recording normals only: independent of the normal_run recording
    for name in MODELS:
        det = AnomalyDetector(name).fit(Xn_tr, Xn_va, names, TARGET_FAR, exclude)
        c = pool([evaluate(det, D, test, names)])
        detD = AnomalyDetector(name).fit(D["X"][trD], D["X"][vaD], names, TARGET_FAR, exclude)
        far_d = float(detD.predict(wn["X"]).mean())
        out["anomaly"][name] = {"C": {k: c[k] for k in ("roc_auc", "pr_auc", "precision", "recall", "f1", "false_alarm_rate")},
                                "C_recall_by_injected_share": {b: v["recall"] for b, v in c["by_injected_share"].items()},
                                "D_false_alarm_rate_on_independent_normal": far_d}
    json.dump(out, open(ROOT / "reports" / "independent_normal_eval.json", "w"), indent=1)
    L = ["# Independent-session evaluation (raw normal_run_data, a different drive)\n",
         "C = trained and calibrated on the independent normal recording, tested on the four attack recordings. "
         "D = models trained on attack-recording normals only, false-alarm rate on the independent normal recording.\n",
         "| model | C ROC-AUC | C PR-AUC | C precision | C recall | C false-alarm rate | D false-alarm rate |\n|---|---|---|---|---|---|---|"]
    for k, v in out["anomaly"].items():
        c = v["C"]
        L.append(f"| {k} | {c['roc_auc']:.4f} | {c['pr_auc']:.4f} | {c['precision']:.4f} | {c['recall']:.4f} | {c['false_alarm_rate']:.4f} | {v['D_false_alarm_rate_on_independent_normal']:.4f} |")
    r = out["rules"]
    c = r["C_profile_from_independent_normal"]
    L += ["", f"Rules R1-R5, profile from the independent recording (C): precision {c['precision']:.4f}, recall {c['recall']:.4f}, "
              f"false-alarm rate {c['false_alarm_rate']:.4f}; false alarms by file {c['false_alarms_by_file']}",
          f"Rules, false-alarm rate on the independent normal recording (D): profile from attack-free tail {r['D_far_on_independent_normal']['profile_from_attack_free_tail']['false_alarm_rate']:.4f}, "
          f"profile from all attack recordings {r['D_far_on_independent_normal']['profile_from_all_attack_recordings']['false_alarm_rate']:.4f}"]
    open(ROOT / "reports" / "independent_normal_eval.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))
    print(json.dumps(r["D_far_on_independent_normal"]["profile_from_attack_free_tail"]["rule_fire_rate"]))
