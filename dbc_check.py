"""Check whether a DBC file decodes real signals from a CAN recording (Linux).
Usage: python3 src/dbc_check.py FILE.dbc [more.dbc ...]   (uses data/frames/normal.npz, the attack-free recording)
Per DBC signal: is the message on the bus, is the signal constant, does it stay in its declared range,
is it smooth (physical signals change gradually; counters, checksums and ID-cycled bytes do not).
Little-endian (@1) signals only. Writes reports/dbc_validation.md
"""
import re
import sys

import numpy as np

from common import ROOT, load_frames

BO = re.compile(r"^BO_\s+(\d+)\s+(\w+)\s*:\s*(\d+)")
SG = re.compile(r"^\s*SG_\s+(\w+)\s*:\s*(\d+)\|(\d+)@([01])([+-])\s*\(([^,]+),([^)]+)\)\s*\[([^|]+)\|([^\]]+)\]\s*\"([^\"]*)\"")


def parse_dbc(path):
    msgs, cur = {}, None
    for line in open(path, errors="replace"):
        m = BO.match(line)
        if m:
            cur = {"id": int(m.group(1)), "name": m.group(2), "dlc": int(m.group(3)), "signals": []}
            msgs[cur["id"]] = cur
            continue
        s = SG.match(line)
        if s and cur is not None:
            cur["signals"].append({"name": s.group(1), "start": int(s.group(2)), "len": int(s.group(3)), "little": s.group(4) == "1",
                                   "signed": s.group(5) == "-", "factor": float(s.group(6)), "offset": float(s.group(7)),
                                   "min": float(s.group(8)), "max": float(s.group(9)), "unit": s.group(10)})
    return msgs


def decode(data, sig):
    if not sig["little"]:
        raise NotImplementedError("big-endian (@0) signals are not supported")
    raw = np.zeros(len(data), dtype=np.int64)
    for b in range(data.shape[1]):                      # assemble 64-bit little-endian word
        raw |= data[:, b].astype(np.int64) << (8 * b)
    v = (raw >> sig["start"]) & ((1 << sig["len"]) - 1)
    if sig["signed"]:
        v = np.where(v >= 1 << (sig["len"] - 1), v - (1 << sig["len"]), v)
    return v * sig["factor"] + sig["offset"]


def check(path, frames):
    rows = []
    for mid, msg in parse_dbc(path).items():
        sel = frames["can_id"] == mid
        for sig in msg["signals"]:
            if not sel.any():
                rows.append((msg["name"], sig["name"], hex(mid), 0, "message ID never appears on the bus", None)); continue
            v = decode(frames["data"][sel], sig)
            step = np.abs(np.diff(v))
            span = max(sig["max"] - sig["min"], 1e-9)
            inr = float(((v >= sig["min"]) & (v <= sig["max"])).mean())
            if v.min() == v.max():
                verdict = f"constant ({v[0]:g} {sig['unit']}) for the whole recording: not a live signal"
            elif len(np.unique(v)) <= 20 and float(np.median(step)) > 0.05 * span:
                verdict = "few distinct values with large jumps: counter / ID-cycled field, not a physical signal"
            elif inr < 0.99:
                verdict = f"only {inr:.1%} of values inside the declared range"
            else:
                verdict = "plausible (varies, in range, smooth): still needs confirmation against a known reference"
            rows.append((msg["name"], sig["name"], hex(mid), int(sel.sum()),
                         verdict, f"min {v.min():g} / median {np.median(v):g} / max {v.max():g} {sig['unit']}"))
    return rows


if __name__ == "__main__":
    frames = load_frames("normal", apply_ignore=False)
    L = ["# DBC validation against the attack-free recording (normal_run_data)\n"]
    for p in sys.argv[1:]:
        L.append(f"## {p.split('/')[-1]}\n\n| message | signal | ID | frames | verdict | decoded range |\n|---|---|---|---|---|---|")
        for r in check(p, frames):
            L.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5] or ''} |")
        L.append("")
    (ROOT / "reports").mkdir(exist_ok=True)
    open(ROOT / "reports" / "dbc_validation.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))
