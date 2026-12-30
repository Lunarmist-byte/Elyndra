"""Step 4: rule-based baseline diagnostics for CAN-bus traffic (Linux).

All rules are derived from the normal-behaviour profile (data/normal_profile.json, step 3). They work on
100 ms windows of frames and are fully vectorised; the same code serves batch evaluation and single-window
(real-time) use:   engine.diagnose_window(ts, can_ids, dlc, data)  ->  report dict (shared report schema).

Rules (frame level, then aggregated per window)
  R1 flood      : >= dos_min_id0 frames with ID 0x000 (never present in normal traffic)  -> DOS_FLOODING
  R2 unknown ID : frames whose ID is not in the profile (ID 0x000 below the flood limit counts here)
                                                                                   -> FUZZING_INJECTION
  R3 count      : frames of one ID in the window above the normal maximum   (0x316 -> RPM_SPOOFING,
                  0x43f -> GEAR_SPOOFING, other IDs -> unclassified CAN anomaly)
  R4 gap        : two frames of the same ID closer than gap_factor x its normal 1st-percentile period
  R5 DLC        : DLC not seen for that ID in normal traffic
  R6 byte range : a data byte outside the [min, max] seen for that ID in normal traffic (OFF by default: it
                  fires on ~75 % of normal windows from other driving sessions, see reports/)
Priority when several fire: flood > fuzzing > RPM spoofing > gear spoofing > unclassified.
Confidence values below are rule-strength heuristics, not calibrated probabilities (calibration: step 9).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import numpy as np

from common import ROOT, W, load_ignored_ids

RPM_ID, GEAR_ID = 0x316, 0x43F
TABLE = 2048  # 11-bit standard CAN IDs; anything larger is treated as unknown

CLASS_NAMES = {0: "NORMAL", 1: "DOS_FLOODING", 2: "FUZZING_INJECTION", 3: "RPM_SPOOFING", 4: "GEAR_SPOOFING", 5: "CAN_ANOMALY_UNCLASSIFIED"}
SEVERITY = {1: "HIGH", 2: "MEDIUM", 3: "HIGH", 4: "HIGH", 5: "LOW"}
CAUSES = {
    1: ["A node is flooding the bus with highest-priority ID 0x000 frames (denial of service)",
        "Compromised ECU or malicious device on the OBD-II / CAN access point"],
    2: ["Random-ID / random-payload frames injected on the bus (fuzzing)",
        "Faulty or compromised node transmitting undefined messages"],
    3: ["Forged RPM (0x316) frames sent in addition to the genuine ECU frames",
        "Compromised node impersonating the engine ECU"],
    4: ["Forged gear (0x43f) frames sent in addition to the genuine ECU frames",
        "Compromised node impersonating the transmission ECU"],
    5: ["Traffic deviates from the normal profile (timing, length or payload) without a known attack signature"],
}


@dataclass
class RuleConfig:
    dos_min_id0: int = 3          # fewer ID-0 frames are treated as unknown-ID frames (fuzzing can hit ID 0)
    min_unknown: int = 1          # unknown-ID frames needed for R2
    count_margin: int = 0         # R3 fires when count > normal max + margin
    gap_factor: float = 0.5       # R4 fires when same-ID gap < gap_factor * normal p01 period
    use_count: bool = True
    use_gap: bool = True
    use_dlc: bool = True
    use_range: bool = False       # off by default: byte ranges from one session do not transfer to others (see eval)


class CanRuleEngine:
    def __init__(self, profile: dict | str | None = None, config: RuleConfig | None = None):
        if profile is None:
            profile = ROOT / "data" / "normal_profile.json"
        if not isinstance(profile, dict):
            profile = json.load(open(profile))
        self.cfg = config or RuleConfig()
        self.ignored = np.array(load_ignored_ids(), dtype=np.int64)   # session-specific IDs: frames are dropped
        self.ids = np.array(sorted(int(k, 16) for k in profile), dtype=np.int64)
        self.kpos = {int(i): j for j, i in enumerate(self.ids)}
        self.known = np.zeros(TABLE, bool)
        self.allowed_dlc = np.zeros((TABLE, 9), bool)
        self.bmin = np.zeros((TABLE, 8), np.int16)
        self.bmax = np.full((TABLE, 8), 255, np.int16)
        self.gap_min = np.zeros(TABLE)
        self.count_max = np.zeros(len(self.ids))
        for k, v in profile.items():
            i = int(k, 16)
            if i >= TABLE:
                continue
            self.known[i] = True
            self.allowed_dlc[i, v["dlc_allowed"]] = True
            self.bmin[i], self.bmax[i] = v["byte_min"], v["byte_max"]
            self.gap_min[i] = (v["period_p01_ms"] or 0.0) / 1e3
            self.count_max[self.kpos[i]] = v["win_count_max"]

    # ------------------------------------------------------------- frame level + window aggregation
    def aggregate(self, ts, ids, dlc, data, start=None):
        """Per-window rule statistics. `start` = index of the first frame of each window; default: the
        100 ms grid used by make_windows. Returns a dict of per-window arrays."""
        ts = np.asarray(ts, float); ids = np.asarray(ids, np.int64); dlc = np.asarray(dlc, np.int64)
        data = np.asarray(data, np.int16)
        if len(self.ignored) and np.isin(ids, self.ignored).any():
            keep = ~np.isin(ids, self.ignored)
            ts, ids, dlc, data = ts[keep], ids[keep], dlc[keep], data[keep]
            start = None
        if len(ts) == 0:
            raise ValueError("no frames left after dropping ignored IDs")
        if start is None:
            wid = np.floor((ts - ts[0]) / W).astype(np.int64)
            _, start = np.unique(wid, return_index=True)
        start = np.asarray(start)
        nw, nk = len(start), len(self.ids)
        cnt = np.diff(np.r_[start, len(ids)])
        widx = np.repeat(np.arange(nw), cnt)
        idc = np.minimum(ids, TABLE - 1)
        known = self.known[idc] & (ids < TABLE)

        def rsum(x):
            return np.add.reduceat(np.asarray(x, np.int64), start)

        id0 = ids == 0
        unk = ~known & ~id0
        dlc_bad = known & ~self.allowed_dlc[idc, np.minimum(dlc, 8)]
        range_bad = known & np.any((data < self.bmin[idc]) | (data > self.bmax[idc]), axis=1)

        kidx = np.searchsorted(self.ids, ids).clip(0, nk - 1)
        cnt_mat = np.bincount(widx[known] * nk + kidx[known], minlength=nw * nk).reshape(nw, nk)
        # same-ID gap rule (frames in time order within an ID)
        order = np.argsort(ids, kind="stable")
        so, st = ids[order], ts[order]
        same = np.r_[False, so[1:] == so[:-1]]
        gap = np.r_[np.inf, np.diff(st)]
        fast_sorted = same & known[order] & (gap < self.cfg.gap_factor * self.gap_min[idc[order]]) & (self.gap_min[idc[order]] > 0)
        fast = np.zeros(len(ids), bool); fast[order] = fast_sorted
        fast_mat = np.bincount(widx[fast] * nk + kidx[fast], minlength=nw * nk).reshape(nw, nk)

        return {
            "n_frames": cnt, "n_id0": rsum(id0), "n_unknown": rsum(unk), "n_dlc_bad": rsum(dlc_bad),
            "n_range_bad": rsum(range_bad), "cnt_mat": cnt_mat, "fast_mat": fast_mat,
            "start": start,
        }

    # ------------------------------------------------------------- decision
    def decide(self, agg, cfg: RuleConfig | None = None):
        """Window decisions from aggregates. Returns (pred_class int array 0..5, rule_hits dict of bool arrays)."""
        c = cfg or self.cfg
        nk = len(self.ids)
        excess = agg["cnt_mat"] > (self.count_max + c.count_margin)[None, :]
        fast = agg["fast_mat"] > 0
        j_rpm, j_gear = self.kpos.get(RPM_ID, -1), self.kpos.get(GEAR_ID, -1)
        flood = agg["n_id0"] >= c.dos_min_id0
        unknown = (agg["n_unknown"] + np.where(flood, 0, agg["n_id0"])) >= c.min_unknown
        hits = {"R1_flood": flood, "R2_unknown_id": unknown}
        rpm = np.zeros(len(flood), bool); gear = rpm.copy(); other = rpm.copy()
        spoof_signal = (excess if c.use_count else np.zeros_like(excess)) | (fast if c.use_gap else np.zeros_like(fast))
        if j_rpm >= 0:
            rpm = spoof_signal[:, j_rpm]
        if j_gear >= 0:
            gear = spoof_signal[:, j_gear]
        others = spoof_signal.copy()
        for j in (j_rpm, j_gear):
            if j >= 0:
                others[:, j] = False
        hits["R3_count"] = (excess.any(1) if c.use_count else np.zeros(len(flood), bool))
        hits["R4_gap"] = (fast.any(1) if c.use_gap else np.zeros(len(flood), bool))
        hits["R5_dlc"] = (agg["n_dlc_bad"] > 0) if c.use_dlc else np.zeros(len(flood), bool)
        hits["R6_range"] = (agg["n_range_bad"] > 0) if c.use_range else np.zeros(len(flood), bool)
        other = others.any(1) | hits["R5_dlc"] | hits["R6_range"]
        pred = np.zeros(len(flood), np.int8)
        pred[other] = 5
        pred[gear] = 4
        pred[rpm] = 3
        pred[unknown] = 2
        pred[flood] = 1
        return pred, hits

    def evaluate_frames(self, ts, ids, dlc, data, cfg: RuleConfig | None = None):
        agg = self.aggregate(ts, ids, dlc, data)
        pred, hits = self.decide(agg, cfg)
        return agg, pred, hits

    # ------------------------------------------------------------- single window -> report
    def diagnose_window(self, ts, can_ids, dlc, data) -> dict[str, Any]:
        """Real-time use: one ~100 ms window of frames. Returns a DiagnosticReport-style dict."""
        n = len(ts)
        if n == 0:
            return {"status": "INSUFFICIENT_DATA", "fault_category": "NONE", "is_calibratable": False, "severity": "NONE",
                    "confidence": 0.0, "source": "RULE", "probable_causes": [], "supporting_evidence": {"frames": 0}}
        agg = self.aggregate(ts, can_ids, dlc, data, start=np.array([0]))
        pred, hits = self.decide(agg)
        k = int(pred[0])
        ids = np.asarray(can_ids)
        ev = {"frames": int(n), "frames_id_0x000": int(agg["n_id0"][0]), "frames_unknown_id": int(agg["n_unknown"][0]),
              "frames_dlc_violation": int(agg["n_dlc_bad"][0]), "frames_byte_out_of_range": int(agg["n_range_bad"][0]),
              "rules_fired": [r for r, h in hits.items() if bool(h[0])]}
        over = {hex(int(self.ids[j])): int(agg["cnt_mat"][0, j])
                for j in np.flatnonzero(agg["cnt_mat"][0] > self.count_max + self.cfg.count_margin)}
        if over:
            ev["ids_over_normal_count"] = {i: {"count": c, "normal_max": float(self.count_max[self.kpos[int(i, 16)]])} for i, c in over.items()}
        fastids = {hex(int(self.ids[j])): int(agg["fast_mat"][0, j]) for j in np.flatnonzero(agg["fast_mat"][0] > 0)}
        if fastids:
            ev["ids_with_too_short_gaps"] = fastids
        unk = np.unique(ids[~self.known[np.minimum(ids, TABLE - 1)] | (ids >= TABLE)])
        if len(unk):
            ev["unknown_ids_seen"] = [hex(int(i)) for i in unk[:10]]
        if k == 0:
            return {"status": "HEALTHY", "fault_category": "NONE", "is_calibratable": False, "severity": "NONE",
                    "confidence": 0.9, "source": "RULE", "probable_causes": [], "supporting_evidence": ev}
        strength = {1: min(1.0, agg["n_id0"][0] / 20), 2: min(1.0, (agg["n_unknown"][0] + agg["n_id0"][0]) / 10),
                    3: 1.0 if over.get(hex(RPM_ID)) else 0.5, 4: 1.0 if over.get(hex(GEAR_ID)) else 0.5, 5: 0.0}[k]
        conf = round(0.5 if k == 5 else 0.75 + 0.24 * float(strength), 3)
        return {"status": "ANOMALY_UNKNOWN" if k == 5 else "FAULT_DETECTED", "fault_category": CLASS_NAMES[k],
                "is_calibratable": False, "severity": SEVERITY[k], "confidence": conf, "source": "RULE",
                "probable_causes": CAUSES[k], "supporting_evidence": ev}
