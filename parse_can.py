"""Step 2a: parse raw HCRL Car-Hacking CSV logs into compact frame-level numpy files.

Raw format (no header): timestamp, CAN_ID(hex), DLC, byte1..byteDLC (hex), flag(R/T)
Frames with DLC < 8 have fewer columns, so the flag sits at column 3+DLC.
Output (.npz): ts float64, can_id uint16, dlc uint8, data uint8[N,8] (zero-padded), y uint8 (0=R,1=T)
"""
import sys, numpy as np, pandas as pd

HEX = {f"{i:02x}": i for i in range(256)}
HEX.update({f"{i:02X}": i for i in range(256)})
NAMES = ["ts", "id", "dlc"] + [f"b{i}" for i in range(8)] + ["flag"]

def parse(path, out, chunk=500_000):
    parts = {k: [] for k in ("ts", "can_id", "dlc", "data", "y")}
    bad = 0
    for df in pd.read_csv(path, header=None, names=NAMES, dtype=str, chunksize=chunk,
                          engine="c", skip_blank_lines=True):
        n = len(df)
        dlc = pd.to_numeric(df["dlc"], errors="coerce").fillna(-1).astype(int).values
        ok = (dlc >= 0) & (dlc <= 8)
        bad += int((~ok).sum())
        dlc = np.where(ok, dlc, 0)
        raw = df.iloc[:, 3:11].values  # 8 data columns (object, may hold NaN / flag)
        flag = df.iloc[:, :].values[np.arange(n), 3 + dlc]
        # data bytes: only first dlc columns are valid
        data = np.zeros((n, 8), dtype=np.uint8)
        for j in range(8):
            col = pd.Series(raw[:, j]).map(HEX).fillna(0).values.astype(np.uint8)
            data[:, j] = np.where(dlc > j, col, 0)
        id_ = pd.Series(df["id"].values).map(lambda s: int(s, 16)).values.astype(np.uint16)
        y = (pd.Series(flag).astype(str).str.strip() == "T").values.astype(np.uint8)
        parts["ts"].append(df["ts"].astype(float).values)
        parts["can_id"].append(id_); parts["dlc"].append(dlc.astype(np.uint8))
        parts["data"].append(data); parts["y"].append(y)
    arrs = {k: np.concatenate(v) for k, v in parts.items()}
    np.savez_compressed(out, **arrs)
    print(path, "frames:", len(arrs["y"]), "attack:", int(arrs["y"].sum()), "bad_dlc:", bad)

if __name__ == "__main__":
    parse(sys.argv[1], sys.argv[2])
