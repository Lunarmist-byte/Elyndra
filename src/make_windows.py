"""Step 2b: build 100 ms time-window features + labels from parsed frame files (Linux).

Run:  python3 src/make_windows.py        (reads data/frames/*.npz, writes data/windows_*.npz)

Window = 100 ms of bus time; empty windows (capture gaps) are skipped.
Per window: X (features), y_cls (0 normal, 1 DoS, 2 fuzzy, 3 RPM, 4 gear), y_frac (share of injected
frames), t0 (window start time), seg (recording segment id, new segment after a gap > 1 s) and
src (source file index) and dup (window belongs to a recording already present in an earlier file:
drop dup windows before training/testing). Use `seg` for group/time-aware train/test splits.

Known IDs are taken from CLEAN traffic only (windows with no injected frame, nor next to one).
IDs that appear in only some recordings (e.g. 0x2b0) are session-specific: they are written to
data/ignored_ids.json and their frames are dropped before feature extraction (common.load_frames), so a model
cannot learn the recording session instead of the fault.
"""
import json

import numpy as np

from common import ROOT, FRAMES, W, available_sources, clean_mask, duplicate_segments, frame_segments, load_frames

CLASSES = {"normal": 0, "dos": 1, "fuzzy": 2, "rpm": 3, "gear": 4}
ATTACK_FILES = ("dos", "fuzzy", "rpm", "gear")


def known_ids(dups, min_clean_frames=100):
    """(known IDs, capture-specific IDs) from clean traffic; duplicate recordings are counted once."""
    per_file = []
    for n in available_sources():
        d = np.load(FRAMES / f"{n}.npz")
        m = clean_mask(d["ts"], d["y"]) & ~np.isin(frame_segments(d["ts"]), list(dups[n]))
        if not m.any():
            continue
        u, c = np.unique(d["can_id"][m], return_counts=True)
        per_file.append({int(i): int(k) for i, k in zip(u, c)})
    total = {}
    for pf in per_file:
        for i, k in pf.items():
            total[i] = total.get(i, 0) + k
    K = np.array(sorted(i for i, k in total.items() if k >= min_clean_frames), dtype=np.int64)
    specific = [int(i) for i in K if sum(pf.get(int(i), 0) >= min_clean_frames for pf in per_file) < len(per_file)]
    return K, specific


def windows(name, K, dup_segs):
    d = load_frames(name)
    ts, ids, dlc, data, y = d["ts"], d["can_id"].astype(np.int64), d["dlc"], d["data"], d["y"]
    if not np.all(np.diff(ts) >= 0):
        raise ValueError(f"{name}: timestamps are not sorted")
    wid = np.floor((ts - ts[0]) / W).astype(np.int64)
    uw, start, cnt = np.unique(wid, return_index=True, return_counts=True)
    nw = len(uw)
    widx = np.repeat(np.arange(nw), cnt)
    n = cnt.astype(np.float64)

    def rsum(x):
        return np.add.reduceat(x.astype(np.float64), start)

    gap = np.r_[0.0, np.diff(ts)]
    gap_nan = gap.copy(); gap_nan[start] = np.nan          # no gap across window starts
    gz = np.nan_to_num(gap_nan)
    g_mean = rsum(gz) / np.maximum(n - 1, 1)
    g_std = np.sqrt(np.maximum(rsum(gz ** 2) / np.maximum(n - 1, 1) - g_mean ** 2, 0))
    g_min = np.minimum.reduceat(np.where(np.isnan(gap_nan), 1e9, gap_nan), start); g_min[g_min > 1e8] = 0
    g_max = np.maximum.reduceat(gz, start)

    kidx = np.clip(np.searchsorted(K, ids), 0, len(K) - 1)
    is_known = K[kidx] == ids
    cnt_mat = np.bincount(widx[is_known] * len(K) + kidx[is_known], minlength=nw * len(K)).reshape(nw, len(K)).astype(np.float64)
    p = cnt_mat / n[:, None]
    ent = -np.sum(np.where(p > 0, p * np.log2(np.where(p > 0, p, 1)), 0), axis=1)
    if (~is_known).any():
        pair = np.unique(np.c_[widx[~is_known], ids[~is_known]], axis=0)
        n_unk_uniq = np.bincount(pair[:, 0], minlength=nw).astype(np.float64)
    else:
        n_unk_uniq = np.zeros(nw)

    dsum = data.astype(np.float64)
    bmean = np.add.reduceat(dsum, start, axis=0) / n[:, None]
    bstd = np.sqrt(np.maximum(np.add.reduceat(dsum ** 2, start, axis=0) / n[:, None] - bmean ** 2, 0))
    same_id_prev = np.r_[False, ids[1:] == ids[:-1]]; same_id_prev[start] = False
    order = np.argsort(ids, kind="stable")                  # time order is kept within each ID
    o_ids, o_data, o_w = ids[order], data[order], wid[order]
    dup_sorted = np.r_[False, (o_ids[1:] == o_ids[:-1]) & (o_w[1:] == o_w[:-1]) & np.all(o_data[1:] == o_data[:-1], axis=1)]
    dup = np.empty(len(ids), bool); dup[order] = dup_sorted  # same payload as previous frame of that ID, same window

    feats = {
        "n_frames": n, "gap_mean": g_mean, "gap_std": g_std, "gap_min": g_min, "gap_max": g_max,
        "n_unique_ids": (cnt_mat > 0).sum(1) + 0.0, "n_unknown_frames": rsum(~is_known), "n_unknown_ids": n_unk_uniq,
        "id_entropy": ent, "frac_id0": rsum(ids == 0) / n, "frac_same_id_prev": rsum(same_id_prev) / n,
        "frac_dup_payload": rsum(dup) / n, "dlc_mean": rsum(dlc) / n, "frac_dlc_not8": rsum(dlc != 8) / n,
    }
    names = list(feats) + [f"cnt_{hex(int(k))}" for k in K] + [f"bmean_{i}" for i in range(8)] + [f"bstd_{i}" for i in range(8)]
    X = np.column_stack([feats[k] for k in feats] + [cnt_mat, bmean, bstd]).astype(np.float32)
    yfrac = (rsum(y) / n).astype(np.float32)
    lab = np.where(yfrac > 0, CLASSES[name], 0).astype(np.uint8)
    t0 = ts[start]
    seg = frame_segments(ts)[start]
    dup = np.isin(seg, list(dup_segs))
    return X, names, yfrac, lab, t0, seg, dup


if __name__ == "__main__":
    dups = duplicate_segments()
    print("duplicate (byte-identical) segments:", {k: sorted(v) for k, v in dups.items() if v})
    K_all, specific = known_ids(dups)
    (ROOT / "data").mkdir(exist_ok=True)
    json.dump(specific, open(ROOT / "data" / "ignored_ids.json", "w"))          # frames of these IDs are dropped (see common.load_frames)
    json.dump([], open(ROOT / "data" / "capture_specific_features.json", "w"))   # kept for compatibility: no feature columns to exclude
    K = np.array([k for k in K_all if int(k) not in set(specific)], dtype=np.int64)
    json.dump([int(k) for k in K], open(ROOT / "data" / "known_ids.json", "w"))
    print(f"{len(K)} known IDs; session-specific IDs ignored: {[hex(i) for i in specific]}")
    for src, n in enumerate(available_sources()):
        X, names, yf, lab, t0, seg, dup = windows(n, K, dups[n])
        np.savez_compressed(ROOT / "data" / f"windows_{n}.npz", X=X, y_frac=yf, y_cls=lab, t0=t0, seg=seg, dup=dup,
                            src=np.full(len(lab), src, dtype=np.int8), names=np.array(names))
        print(f"{n}: {X.shape} attack_windows={int((lab > 0).sum())} normal={int((lab == 0).sum())} segments={int(seg.max()) + 1} duplicate_windows={int(dup.sum())}")
