"""Step 2a: parse raw CAN logs into compact frame-level numpy files (Linux).

Usage:
    python3 src/parse_can.py IN.csv OUT.npz                     # HCRL attack CSVs (default)
    python3 src/parse_can.py IN.txt OUT.npz --format normal_txt # HCRL attack-free text log

HCRL CSV (no header): timestamp, CAN_ID(hex), DLC, byte1..byteDLC (hex), flag(R/T)
  Frames with DLC < 8 have fewer columns, so the flag sits at column 3+DLC.
normal_txt (assumed layout, one frame per line):
  Timestamp: 1479121434.850202   ID: 0350   000   DLC: 8   05 28 84 66 6d 00 00 a2
  NOTE: this layout is written from the dataset's documentation and was only tested on synthetic
  lines. Check it on the first lines of the real file and adjust NORMAL_RE if needed.

Output .npz: ts float64, can_id uint16, dlc uint8, data uint8[N,8] (zero padded), y uint8 (0=R, 1=T).
Malformed rows are dropped and counted. Handles CRLF line endings.
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

HEX = {f"{i:02x}": i for i in range(256)}
HEX.update({f"{i:02X}": i for i in range(256)})
NAMES = ["ts", "id", "dlc"] + [f"b{i}" for i in range(8)] + ["flag"]
NORMAL_RE = re.compile(
    r"Timestamp:\s*(?P<ts>[\d.]+)\s+ID:\s*(?P<id>[0-9a-fA-F]{1,4})\s+\S+\s+DLC:\s*(?P<dlc>\d)\s*(?P<data>(?:[0-9a-fA-F]{2}\s*)*)")


def _save(out, parts, bad, src):
    if not parts["ts"]:
        raise SystemExit(f"{src}: no valid frames found")
    arrs = {k: np.concatenate(v) for k, v in parts.items()}
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, **arrs)
    print(f"{src}: frames={len(arrs['y'])} attack={int(arrs['y'].sum())} dropped_malformed={bad}")


def parse_hcrl_csv(path, out, chunk=500_000):
    parts = {k: [] for k in ("ts", "can_id", "dlc", "data", "y")}
    bad = 0
    for df in pd.read_csv(path, header=None, names=NAMES, dtype=str, chunksize=chunk,
                          engine="c", skip_blank_lines=True):
        dlc_all = pd.to_numeric(df["dlc"], errors="coerce")
        ts_all = pd.to_numeric(df["ts"], errors="coerce")
        id_ok = df["id"].str.fullmatch(r"[0-9a-fA-F]{1,4}", na=False)
        valid = dlc_all.between(0, 8) & ts_all.notna() & id_ok
        bad += int((~valid).sum())
        df, dlc_s, ts_s = df[valid], dlc_all[valid], ts_all[valid]
        if df.empty:
            continue
        n = len(df)
        dlc = dlc_s.astype(int).to_numpy()
        vals = df.to_numpy(dtype=object)
        flag = pd.Series(vals[np.arange(n), 3 + dlc]).astype(str).str.strip()
        ok = flag.isin(["R", "T"]).to_numpy().copy()
        data = np.zeros((n, 8), dtype=np.uint8)
        for j in range(8):
            col = pd.Series(vals[:, 3 + j]).map(HEX)
            need = dlc > j
            ok &= ~(need & col.isna().to_numpy())          # a needed data byte is not valid hex
            data[:, j] = np.where(need, col.fillna(0).to_numpy(), 0).astype(np.uint8)
        bad += int((~ok).sum())
        ids = df["id"].map(lambda s: int(s, 16)).to_numpy().astype(np.uint16)
        y = (flag == "T").to_numpy().astype(np.uint8)
        parts["ts"].append(ts_s.to_numpy(dtype=float)[ok]); parts["can_id"].append(ids[ok])
        parts["dlc"].append(dlc.astype(np.uint8)[ok]); parts["data"].append(data[ok]); parts["y"].append(y[ok])
    _save(out, parts, bad, path)


def parse_normal_txt(path, out):
    ts, ids, dlcs, data, bad = [], [], [], [], 0
    with open(path, "r", errors="replace") as f:
        for line in f:
            if not line.strip():
                continue
            m = NORMAL_RE.search(line)
            if not m:
                bad += 1
                continue
            d = m.group("data").split()
            n = int(m.group("dlc"))
            if n > 8 or len(d) < n:
                bad += 1
                continue
            row = [int(x, 16) for x in d[:n]] + [0] * (8 - n)
            ts.append(float(m.group("ts"))); ids.append(int(m.group("id"), 16)); dlcs.append(n); data.append(row)
    parts = {"ts": [np.array(ts, dtype=float)], "can_id": [np.array(ids, dtype=np.uint16)],
             "dlc": [np.array(dlcs, dtype=np.uint8)], "data": [np.array(data, dtype=np.uint8).reshape(-1, 8)],
             "y": [np.zeros(len(ts), dtype=np.uint8)]}
    _save(out, parts, bad, path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input"); ap.add_argument("output")
    ap.add_argument("--format", choices=["hcrl_csv", "normal_txt"], default="hcrl_csv")
    a = ap.parse_args()
    (parse_hcrl_csv if a.format == "hcrl_csv" else parse_normal_txt)(a.input, a.output)
