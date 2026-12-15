# Fault Set and Label Definitions (Member 2: AI Diagnosis and Fault Detection)

Data source: HCRL Car-Hacking dataset (CAN bus logs, 4 attack captures + 1 attack-free capture).
Frame format: `timestamp, CAN_ID(hex), DLC, byte1..byteDLC, flag` (R = normal, T = injected).

## Fault classes (v1)

| Label | Class | Category | How it appears on the bus | Key evidence signals | Severity |
|---|---|---|---|---|---|
| 0 | Normal | none | All IDs at their usual periods (10/20/50/100 ms), DLC as expected | none | n/a |
| 1 | DoS / bus flooding | Communication fault | Frames with ID 0x000 (highest priority) injected about every 0.5 ms; legitimate frames delayed or starved | share of ID 0x000, inter-frame gap shrinks, window frame count rises | Critical |
| 2 | Fuzzing / random injection | Communication / integrity fault | Frames with random IDs (all 2048 possible) and random payloads, including IDs that never occur normally | unknown-ID frames, unique ID count, ID entropy, abnormal byte statistics | High |
| 3 | RPM signal spoofing | Signal-integrity fault | Extra frames with ID 0x316 (RPM message) about every 1 ms next to the real 10 ms frames, with forged payload | 0x316 count per window (normal ~10, attack up to ~70), duplicate payloads, payload bytes inconsistent with the genuine stream | High |
| 4 | Gear signal spoofing | Signal-integrity fault | Extra frames with ID 0x43f (gear message) at a similar rate (about every 1 ms), with forged payload | 0x43f count per window (normal ~10, attack up to ~60), duplicate payloads | Critical |

Severity here is the initial rule-based assignment (affects safety-relevant signals or bus availability); step 9 will refine it
using the duration and rate of each event.

## Label rules
- Frame label: `T` means attack frame, `R` means normal (taken from the dataset).
- Window label (100 ms windows): class of the file's attack type if the window contains at least one `T` frame, else Normal (0).
- `y_frac` stores the share of injected frames in each window, so windows with very few injected frames can be filtered or analysed.
- Binary label = (class != 0).

## Notes and limitations
- All four faults are valid CAN frames, so none would raise a standard DTC. This supports the "faults without DTCs" task.
- The dataset gives cyber-attack faults only. Mechanical faults (sensor drift, stuck signal) are not in it; they can be added later by synthetic fault injection on the normal signals.
- Healthy data currently = `R` frames from the four attack files. `normal_run_data.7z` still needs extracting and must be checked for format.
