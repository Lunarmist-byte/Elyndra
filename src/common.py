"""Shared helpers (Linux): paths, window size, recording segments, duplicate-segment detection.

Finding: the four HCRL attack files each end with the SAME attack-free recording (891,068 frames,
482 s, byte-identical). Without handling, that capture is counted four times (profile, known IDs,
training windows) and leaks between train and test. `duplicate_segments()` finds such repeats.
"""
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FRAMES = ROOT / "data" / "frames"
W = 0.1            # window length, seconds
SEG_GAP_S = 1.0    # a timestamp gap larger than this starts a new recording segment
SOURCE_ORDER = ["dos", "fuzzy", "rpm", "gear", "normal"]


def available_sources():
    return [n for n in SOURCE_ORDER if (FRAMES / f"{n}.npz").exists()]


def frame_segments(ts):
    """Recording-segment id per frame."""
    return np.r_[0, np.cumsum(np.diff(ts) > SEG_GAP_S)].astype(np.int32)


def duplicate_segments(names=None):
    """{source: set(segment ids)} whose frames are byte-identical to a segment seen in an earlier source."""
    seen, dups = set(), {}
    for n in (names or available_sources()):
        d = np.load(FRAMES / f"{n}.npz")
        seg = frame_segments(d["ts"])
        dups[n] = set()
        for s in np.unique(seg):
            m = seg == s
            h = hashlib.md5(d["ts"][m].tobytes() + d["can_id"][m].tobytes() + d["data"][m].tobytes()).hexdigest()
            if h in seen:
                dups[n].add(int(s))
            seen.add(h)
    return dups


def clean_mask(ts, y):
    """True for frames in windows with no injected frame and not adjacent to one."""
    wid = np.floor((ts - ts[0]) / W).astype(np.int64)
    _, st = np.unique(wid, return_index=True)
    bad = np.add.reduceat(y.astype(np.int64), st) > 0
    bad = bad | np.r_[bad[1:], False] | np.r_[False, bad[:-1]]
    return ~np.repeat(bad, np.diff(np.r_[st, len(y)]))


def load_ignored_ids():
    """Legitimate IDs that exist in only some recordings (session-specific ECUs). Their frames are dropped
    before feature extraction, in training and in live use, so sessions with and without them look alike."""
    p = ROOT / "data" / "ignored_ids.json"
    return [int(i) for i in json.load(open(p))] if p.exists() else []


def load_frames(name, apply_ignore=True):
    """Frame arrays of one source as a dict (ts, can_id, dlc, data, y), session-specific IDs removed."""
    d = np.load(FRAMES / f"{name}.npz")
    out = {k: d[k] for k in ("ts", "can_id", "dlc", "data", "y")}
    ign = load_ignored_ids() if apply_ignore else []
    if ign:
        keep = ~np.isin(out["can_id"], ign)
        out = {k: v[keep] for k, v in out.items()}
    return out
