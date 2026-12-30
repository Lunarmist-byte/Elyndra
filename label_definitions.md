# Fault Set and Label Definitions (Member 2: AI Diagnosis and Fault Detection)

## Layer 1: CAN-bus integrity faults (HCRL Car-Hacking dataset)
Frame format: `timestamp, CAN_ID(hex), DLC, byte1..byteDLC, flag` (R = normal, T = injected).
Windows are 100 ms of bus time.

| Label | Class | How it appears on the bus | Key evidence | Severity | is_calibratable |
|---|---|---|---|---|---|
| 0 | Normal | All IDs at their usual periods (10/20/50/100/1000 ms), DLC as expected | none | NONE | false |
| 1 | DoS / bus flooding | ID 0x000 injected about every 0.5 ms; legitimate frames delayed or starved | share of ID 0x000, gap shrinks, frames per window rise | HIGH | false |
| 2 | Fuzzing / random injection | Random IDs (all 2048) and random payloads, mostly IDs that never occur normally | unknown-ID frames, unique-ID count, ID entropy, byte statistics | MEDIUM | false |
| 3 | RPM signal spoofing | Extra 0x316 frames about every 1 ms beside the real 10 ms frames, forged payload | 0x316 count per window (normal ~10, attack up to ~70), duplicate payloads | HIGH | false |
| 4 | Gear signal spoofing | Extra 0x43f frames at a similar rate, forged payload | 0x43f count per window (normal ~10, attack up to ~60), duplicate payloads | HIGH | false |

Severity uses the report scheme NONE / LOW / MEDIUM / HIGH; step 9 will refine it from event duration and rate.

## Layer 2: decoded-signal faults (Elyndra signals, synthetic injection)
Signals: engine_rpm, throttle_pos, map_kpa, stft_pct, ltft_pct, coolant_c.

| Class | Severity | is_calibratable |
|---|---|---|
| FUEL_TRIM_DRIFT | MEDIUM | true |
| MAP_SIGNAL_NOISE | MEDIUM | false |
| MAP_SENSOR_BIAS | HIGH | false |
| THROTTLE_SENSOR_STUCK | HIGH | false |
| THERMAL_OVERHEAT | HIGH | false |

## Report schema (shared by both layers)
`status` (HEALTHY | ANOMALY_UNKNOWN | FAULT_DETECTED | INSUFFICIENT_DATA), `fault_category`, `is_calibratable`,
`severity`, `confidence`, `source` (RULE | ML_PIPELINE | HEALTHY), `probable_causes`, `supporting_evidence`.

## Label rules
- Frame label: `T` = injected, `R` = normal (from the dataset).
- Window label: the file's attack class if the window contains at least one `T` frame, else Normal (0).
- `y_frac` = share of injected frames in the window; use it to study low-injection windows.
- Binary label = (class != 0). Decoded-signal rows: label from `fault_label`; a drift is labelled only once large enough (`label_delay`).

## Notes and limitations
- All Layer-1 faults are valid CAN frames, so none would raise a standard DTC.
- The HCRL data has no throttle, MAP, trim or coolant signals; Layer 2 needs a separate healthy-signal source (real OBD-II logs, a simulator, or Member 1's data). Current Layer-2 data is synthetic.
- Known IDs (26) come from clean traffic only. ID 0x2b0 is legitimate (10 ms, present in the normal_run recording) but absent from three attack recordings, so its frames are ignored in all feature extraction.
- Healthy CAN data: clean windows of the four attack files, the attack-free tail they share, and the independent normal_run_data recording (506 s).
- The provided DBC files do not decode real signals from this data (see reports/dbc_validation.md); Layer-2 signals stay synthetic.
