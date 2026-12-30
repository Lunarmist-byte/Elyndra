"""Generate reproducible mock HCRL logs/CSVs from the checked-in normal profile.

Mock data is synthetic but follows the ground-truth profile: CAN IDs, periods,
payload ranges, DLCs and the checked-in DBC payload layout for 0x350.
"""
from __future__ import annotations

import csv
import json
import random
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MOCK_DATA = DATA / "mock"
LOGS = ROOT / "logs"

PROFILE = json.loads((DATA / "normal_profile.json").read_text())
RNG = np.random.default_rng(20261230)
PY_RNG = random.Random(20261230)

EXTRA_2B0 = {
    "n_frames": 0,
    "period_ms": 100.0,
    "period_p01_ms": 90.0,
    "period_p99_ms": 110.0,
    "jitter_std_ms": 0.5,
    "dlc_allowed": [8],
    "byte_min": [0, 0, 0, 0, 0, 0, 0, 0],
    "byte_max": [0, 0, 0, 0, 0, 0, 0, 255],
    "byte_mean_abs_step": [0, 0, 0, 0, 0, 0, 0, 1],
    "win_count_mean": 0.98,
    "win_count_std": 0.2,
    "win_count_max": 2,
}

DATASETS = {
    "normal": dict(file="normal_run_data.txt", t0=1479121434.0, duration=30.0, attack=None, include_2b0=True),
    "dos": dict(file="DoS_dataset.csv", t0=1478198376.0, duration=30.0, attack="dos", include_2b0=True),
    "fuzzy": dict(file="Fuzzy_dataset.csv", t0=1478195721.0, duration=30.0, attack="fuzzy", include_2b0=False),
    "rpm": dict(file="RPM_dataset.csv", t0=1478191030.0, duration=30.0, attack="rpm", include_2b0=False),
    "gear": dict(file="gear_dataset.csv", t0=1478193190.0, duration=30.0, attack="gear", include_2b0=False),
}


def frame_payload(profile, dlc, state):
    if state is None:
        lo = profile["byte_min"]
        hi = profile["byte_max"]
        state = [PY_RNG.randint(lo[i], hi[i]) for i in range(8)]
    else:
        lo = profile["byte_min"]
        hi = profile["byte_max"]
        steps = profile["byte_mean_abs_step"]
        for i in range(8):
            if lo[i] >= hi[i]:
                state[i] = lo[i]
                continue
            step = max(1.0, float(steps[i]))
            if steps[i] >= 1.0 or PY_RNG.random() < max(0.02, min(0.35, steps[i] * 8.0)):
                delta = max(1, int(round(step * PY_RNG.uniform(0.35, 1.0))))
                delta *= PY_RNG.choice([-1, 1])
                state[i] = min(hi[i], max(lo[i], state[i] + delta))
    return bytes(state[:dlc]), state


def base_events(dataset_name, cfg, profiles):
    t0, duration = cfg["t0"], cfg["duration"]
    known_ids = sorted(int(k, 16) for k in PROFILE)
    if cfg.get("include_2b0"):
        known_ids.append(0x2B0)
    known_ids.sort()
    events = []
    for rank, can_id in enumerate(known_ids):
        key = hex(can_id)
        prof = EXTRA_2B0 if can_id == 0x2B0 else profiles[key]
        period = prof["period_ms"] / 1000.0
        jitter = max(prof.get("jitter_std_ms") or 0.0, 0.0) / 1000.0
        # First 0x316 frame is exactly at t0 so attack CSVs start with the ground-truth ID.
        phase = 0.0 if can_id == 0x316 else 0.0002 * (rank + 1)
        t = t0 + phase
        dlc = max(prof["dlc_allowed"])
        state = None
        n = int((duration - phase) / period) + 1
        for i in range(n):
            if i > 0:
                step = period + RNG.normal(0.0, jitter * 0.35)
                step = min(max(step, period * 0.65), period * 1.35)
                t += step
            if t > t0 + duration:
                break
            payload, state = frame_payload(prof, dlc, state)
            events.append((round(t, 6), can_id, dlc, payload, "R"))
    return events


def attack_events(cfg, attack):
    t0 = cfg["t0"]
    start, end = t0 + 12.0, t0 + 18.0
    events = []
    if attack == "dos":
        payload = bytes(8)
        t, i = start, 0
        while t < end:
            events.append((round(t, 6), 0x000, 8, payload, "T"))
            t += 0.0005
            i += 1
    elif attack == "fuzzy":
        known = {int(k, 16) for k in PROFILE}
        t = start
        while t < end:
            can_id = PY_RNG.choice([x for x in range(0x100, 0x700) if x not in known])
            payload = bytes(PY_RNG.randrange(256) for _ in range(8))
            events.append((round(t, 6), can_id, 8, payload, "T"))
            t += 0.001
    elif attack == "rpm":
        spoof = bytes([0x35, 0x9D, 0xFC, 0x22, 0x9D, 0x3A, 0x31, 0x7D])
        t = start
        while t < end:
            events.append((round(t, 6), 0x316, 8, spoof, "T"))
            t += 0.001
    elif attack == "gear":
        spoof = bytes([0xCC, 0x4F, 0x60, 0xFF, 0x7E, 0xFF, 0x22, 0x1B])
        t = start
        while t < end:
            events.append((round(t, 6), 0x43F, 8, spoof, "T"))
            t += 0.001
    return events


def write_attack_csv(path, events):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for ts, can_id, dlc, payload, label in events:
            w.writerow([f"{ts:.6f}", f"{can_id:X}", dlc, *[f"{b:02X}" for b in payload[:dlc]], label])


def write_normal_txt(path, events):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for ts, can_id, dlc, payload, _ in events:
            data = " ".join(f"{b:02X}" for b in payload[:dlc])
            f.write(f"Timestamp: {ts:.6f}   ID: {can_id:04X}   000   DLC: {dlc}   {data}\n")


def main():
    DATA.mkdir(exist_ok=True)
    MOCK_DATA.mkdir(exist_ok=True)
    LOGS.mkdir(exist_ok=True)
    all_profiles = dict(PROFILE)

    for name, cfg in DATASETS.items():
        events = base_events(name, cfg, all_profiles)
        if cfg["attack"]:
            events += attack_events(cfg, cfg["attack"])
        events.sort(key=lambda e: (e[0], {"R": 0, "T": 1}.get(e[4], 2), e[1]))
        out = MOCK_DATA / cfg["file"]
        if name == "normal":
            write_normal_txt(out, events)
        else:
            write_attack_csv(out, events)
        t_count = sum(1 for e in events if e[4] == "T")
        print(f"{out.name}: {len(events)} frames ({t_count} T, {len(events)-t_count} R)")

    # Two-frame fixture for tests/test_can_pipeline.py: first decodes with sample_vehicle.dbc.
    with (LOGS / "test_can_log.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "can_id", "is_extended_id", "dlc", "data", "source", "label"])
        w.writerow(["1000.0", "0x350", "False", "8", "05 20 04 66 69 00 00 00", "NORMAL", "R"])
        w.writerow(["1000.1", "0x7ff", "False", "8", "DE AD BE EF 00 01 02 03", "NORMAL", "R"])

    # Small vehicle/trip table for the generalization split demo.
    with (DATA / "vehicle_dataset.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["vehicle_id", "trip_id", "condition", "engine_rpm", "vehicle_speed", "coolant_c", "throttle_pos"])
        for trip in range(1, 10):
            for j in range(6):
                rpm = 900 + trip * 120 + j * 180 + (j * 7) % 35
                speed = 15 + trip * 5 + j * 6
                coolant = 82 + (trip + j) % 9
                throttle = 12 + j * 4 + (trip % 3)
                w.writerow([f"VEH_{trip % 3 + 1:02d}", f"TRIP_{trip:02d}", "city" if trip % 2 else "highway", rpm, speed, coolant, throttle])
    print(f"wrote {MOCK_DATA.relative_to(ROOT)}/ HCRL mock fixtures, logs/test_can_log.csv and data/vehicle_dataset.csv")


if __name__ == "__main__":
    main()
