# AI Diagnosis and Fault Detection (Member 2), Linux

Target platform: Linux only (tested on Ubuntu 24, Python 3.12). No Windows-specific code or paths.

Setup:
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    sudo apt install p7zip-full        # to extract normal_run_data.7z:  7z x normal_run_data.7z

Run steps 2-3 (parse, windows, normal profile):
    ./run_pipeline.sh /path/to/raw_csv_dir

Notes: the raw CSVs use Windows line endings (CRLF); the parser handles this. Keep shell scripts in LF format.
Scripts locate the project root from their own file path, so they work from any directory.


# AI Diagnosis and Fault Detection (Member 2): Linux only

Target platform: Linux (developed and tested on Ubuntu 24, Python 3.12). No Windows-specific code or paths.

## Setup
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    sudo apt install p7zip-full          # to extract the attack-free log:  7z x normal_run_data.7z

## Layout
    run_pipeline.sh            steps 2-5: raw CSVs -> frames -> windows -> normal profile -> rules -> anomaly models
    src/common.py              shared paths, window size, recording segments, duplicate-segment detection
    src/rules_can.py           step 4: rule-based CAN diagnostics (batch + single-window report)
    src/eval_rules.py          step 4: hold-out / in-sample evaluation -> reports/
    src/anomaly.py             step 5: anomaly detectors (iforest, ocsvm, pca, autoencoder) + report()
    src/train_anomaly.py       step 5: training, leave-one-recording-out evaluation -> reports/, models/
    models/                    trained anomaly detectors (anomaly_best.joblib = deployed model)
    src/parse_can.py           raw CAN log -> numpy frames (HCRL CSV, or attack-free text log)
    src/make_windows.py        frames -> window features, labels, segment ids, known-ID list
    src/normal_profile.py      clean traffic -> normal-behaviour profile (JSON + Markdown)
    src/fault_injector.py      synthetic decoded-signal faults (Elyndra signals)
    src/diag_starter.py        hybrid engine: rules + Isolation Forest + classifier + report
    data/                      generated files (frames/ is regenerated and not shipped)
    reports/                   rule_baseline_metrics, anomaly_metrics (.md/.json), sample reports
    label_definitions.md       fault classes, label rules, report schema

## Run the CAN pipeline (steps 2-5)
    ./run_pipeline.sh /path/to/raw_csv_dir                       # the four attack CSVs
    ./run_pipeline.sh /path/to/raw_csv_dir /path/to/normal.txt   # plus the attack-free log (see note)

## Run the decoded-signal engine self-test
    python3 src/diag_starter.py

## Notes
- The four attack files end with the SAME attack-free recording (891,068 frames, 482 s, byte-identical). `data/windows_*.npz` has a `dup` flag; drop `dup` windows before training or testing.
- Raw CSVs use Windows line endings (CRLF); the parser handles them. Keep `.sh` files in LF format.
- Scripts find the project root from their own location, so they run from any directory.
- Split train/test by recording segment (`seg` in `data/windows_*.npz`), never at random.
- Exclude the columns listed in `data/capture_specific_features.json` when training.
- The attack-free text-log parser (`--format normal_txt`) was only tested on synthetic lines: check the
  first lines of the real file against the pattern in `src/parse_can.py` before relying on it.




# AI Diagnosis and Fault Detection (Member 2): Linux only

Target platform: Linux (developed and tested on Ubuntu 24, Python 3.12). No Windows-specific code or paths.

## Setup
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    sudo apt install p7zip-full          # to extract the attack-free log:  7z x normal_run_data.7z

## Layout
    run_pipeline.sh            steps 2-5: raw CSVs -> frames -> windows -> normal profile -> rules -> anomaly models
    src/common.py              shared paths, window size, recording segments, duplicate-segment detection
    src/rules_can.py           step 4: rule-based CAN diagnostics (batch + single-window report)
    src/eval_rules.py          step 4: hold-out / in-sample evaluation -> reports/
    src/eval_independent.py    independent-session test on the raw normal_run_data recording
    src/dbc_check.py           checks whether a DBC decodes real signals from the normal recording
    src/anomaly.py             step 5: anomaly detectors (iforest, ocsvm, pca, autoencoder) + report()
    src/train_anomaly.py       step 5: training, leave-one-recording-out evaluation -> reports/, models/
    models/                    trained anomaly detectors (anomaly_best.joblib = deployed model)
    src/parse_can.py           raw CAN log -> numpy frames (HCRL CSV, or attack-free text log)
    src/make_windows.py        frames -> window features, labels, segment ids, known-ID list
    src/normal_profile.py      clean traffic -> normal-behaviour profile (JSON + Markdown)
    src/fault_injector.py      synthetic decoded-signal faults (Elyndra signals)
    src/diag_starter.py        hybrid engine: rules + Isolation Forest + classifier + report
    data/                      generated files (frames/ is regenerated and not shipped)
    reports/                   rule_baseline_metrics, anomaly_metrics (.md/.json), sample reports
    label_definitions.md       fault classes, label rules, report schema

## Run the CAN pipeline (steps 2-5)
    ./run_pipeline.sh /path/to/raw_csv_dir                       # the four attack CSVs
    ./run_pipeline.sh /path/to/raw_csv_dir /path/to/normal_run_data.txt   # plus the attack-free log; any *.dbc in the directory is checked

## Run the decoded-signal engine self-test
    python3 src/diag_starter.py

## Notes
- The four attack files end with the SAME attack-free recording (891,068 frames, 482 s, byte-identical). `data/windows_*.npz` has a `dup` flag; drop `dup` windows before training or testing.
- Raw CSVs use Windows line endings (CRLF); the parser handles them. Keep `.sh` files in LF format.
- Scripts find the project root from their own location, so they run from any directory.
- Split train/test by recording segment (`seg` in `data/windows_*.npz`), never at random.
- Session-specific IDs (`data/ignored_ids.json`, currently 0x2b0) are dropped before feature extraction: `common.load_frames()` in training, `CanRuleEngine` in live use. Do the same in any new code.
- The attack-free text log (`normal_run_data.txt`) parses with `--format normal_txt` (tested on the real file: 988,871 frames).




# Step 5: anomaly detection: results

Detectors are trained on normal windows only; alarm threshold = 99% quantile of held-out normal scores (target false-alarm rate 1%). 56 features (capture-specific columns excluded).

Reference, step-4 rule baseline (hold-out): precision 0.9377, recall 0.9996, F1 0.9677, false-alarm rate 0.0953.

## Protocol A: train and calibrate on the single attack-free recording

| model | ROC-AUC | PR-AUC | precision | recall | F1 | false-alarm rate | recall @1% FAR | ms / window |
|---|---|---|---|---|---|---|---|---|
| iforest | 0.9859 | 0.9894 | 0.9446 | 0.9313 | 0.9379 | 0.0784 | 0.7181 | 0.0079 |
| ocsvm | 0.9913 | 0.9881 | 0.9453 | 0.9992 | 0.9715 | 0.0830 | 0.0000 | 0.0095 |
| pca | 0.9989 | 0.9992 | 0.9419 | 0.9994 | 0.9698 | 0.0885 | 0.9907 | 0.0009 |
| autoencoder | 0.9983 | 0.9987 | 0.9465 | 0.9993 | 0.9722 | 0.0811 | 0.9852 | 0.0010 |

## Protocol B: leave-one-recording-out (calibrated on other sessions, tested on an unseen one)

| model | ROC-AUC | PR-AUC | precision | recall | F1 | false-alarm rate | recall @1% FAR | ms / window |
|---|---|---|---|---|---|---|---|---|
| iforest | 0.9928 | 0.9934 | 0.9890 | 0.7248 | 0.8365 | 0.0116 | 0.8087 | 0.0090 |
| ocsvm | 0.9996 | 0.9997 | 0.9901 | 0.9961 | 0.9931 | 0.0143 | 0.9972 | 0.0162 |
| pca | 0.9999 | 0.9999 | 0.9857 | 0.9980 | 0.9918 | 0.0208 | 0.9986 | 0.0006 |
| autoencoder | 0.9998 | 0.9999 | 0.9853 | 0.9974 | 0.9913 | 0.0213 | 0.9972 | 0.0010 |

Best model (Protocol B mean PR-AUC): **pca**

## Detail: pca, protocol A

| class | windows | recall at alarm threshold | AUC vs normal |
|---|---|---|---|
| DOS_FLOODING | 14056 | 1.0000 | 1.0000 |
| FUZZING_INJECTION | 15822 | 1.0000 | 1.0000 |
| RPM_SPOOFING | 10703 | 0.9982 | 0.9956 |
| GEAR_SPOOFING | 10663 | 0.9989 | 0.9993 |

| injected share | windows | recall |
|---|---|---|
| 0.00-0.05 | 328 | 0.9055 |
| 0.05-0.20 | 960 | 1.0000 |
| 0.20-0.50 | 36728 | 1.0000 |
| 0.50-1.00 | 13228 | 1.0000 |

False-alarm rate on normal windows by distance (in windows) to the nearest attack window:

| distance | windows | false-alarm rate |
|---|---|---|
| 1 | 2400 | 0.2254 |
| 2-5 | 9600 | 0.1081 |
| 6-30 | 22930 | 0.0652 |
| >30 | 765 | 0.1137 |

False alarms by file: {'dos': 1166, 'fuzzy': 1194, 'rpm': 368, 'gear': 432}; false-alarm rate on normal windows containing ID 0x2b0: 0.13910119229593396

## Detail: pca, protocol B

| class | windows | recall at alarm threshold | AUC vs normal |
|---|---|---|---|
| DOS_FLOODING | 14056 | 1.0000 | 1.0000 |
| FUZZING_INJECTION | 15822 | 1.0000 | 1.0000 |
| RPM_SPOOFING | 10703 | 0.9964 | 0.9999 |
| GEAR_SPOOFING | 10663 | 0.9939 | 0.9997 |

| injected share | windows | recall |
|---|---|---|
| 0.00-0.05 | 328 | 0.6890 |
| 0.05-0.20 | 960 | 0.9979 |
| 0.20-0.50 | 36728 | 1.0000 |
| 0.50-1.00 | 13228 | 1.0000 |

False-alarm rate on normal windows by distance (in windows) to the nearest attack window:

| distance | windows | false-alarm rate |
|---|---|---|
| 1 | 2400 | 0.0558 |
| 2-5 | 9600 | 0.0293 |
| 6-30 | 22930 | 0.0137 |
| >30 | 765 | 0.0183 |

False alarms by file: {'dos': 223, 'fuzzy': 463, 'rpm': 21, 'gear': 36}; false-alarm rate on normal windows containing ID 0x2b0: 0.07642922653622745





# DBC validation against the attack-free recording (normal_run_data)

## sample_vehicle.dbc

| message | signal | ID | frames | verdict | decoded range |
|---|---|---|---|---|---|
| EngineData | EngineSpeed | 0x350 | 50661 | constant (2561.25 rpm) for the whole recording: not a live signal | min 2561.25 / median 2561.25 / max 2561.25 rpm |
| EngineData | VehicleSpeed | 0x350 | 50661 | few distinct values with large jumps: counter / ID-cycled field, not a physical signal | min 4 / median 132 / max 244 km/h |

## second_vehicle.dbc

| message | signal | ID | frames | verdict | decoded range |
|---|---|---|---|---|---|
| VehicleStatus | BatteryVoltage | 0x200 | 0 | message ID never appears on the bus |  |
| VehicleStatus | EngineTemperature | 0x200 | 0 | message ID never appears on the bus |  |





# Independent-session evaluation (raw normal_run_data, a different drive)

C = trained and calibrated on the independent normal recording, tested on the four attack recordings. D = models trained on attack-recording normals only, false-alarm rate on the independent normal recording.

| model | C ROC-AUC | C PR-AUC | C precision | C recall | C false-alarm rate | D false-alarm rate |
|---|---|---|---|---|---|---|
| iforest | 0.9849 | 0.9884 | 0.9104 | 0.9969 | 0.1409 | 0.0002 |
| ocsvm | 0.9799 | 0.9730 | 0.8252 | 0.9998 | 0.3040 | 0.0359 |
| pca | 0.9880 | 0.9907 | 0.9216 | 0.9997 | 0.1221 | 0.2580 |
| autoencoder | 0.9925 | 0.9939 | 0.9224 | 0.9998 | 0.1207 | 0.1210 |

Rules R1-R5, profile from the independent recording (C): precision 0.9974, recall 0.9996, false-alarm rate 0.0037; false alarms by file {'dos': 26, 'fuzzy': 50, 'rpm': 34, 'gear': 23}
Rules, false-alarm rate on the independent normal recording (D): profile from attack-free tail 0.0000, profile from all attack recordings 0.0000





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





| ID | frames | period ms | jitter ms | p01-p99 ms | DLC | per-100ms count mean (max) | unique payloads |
|---|---|---|---|---|---|---|---|
| 0x2 | 520386 | 10.819 | 1.224 | 7.605-12.397 | [8] | 9.9 (11) | 176 |
| 0xa0 | 52108 | 99.943 | 0.396 | 98.295-101.536 | [8] | 1.002 (2) | 7383 |
| 0xa1 | 52053 | 99.943 | 0.396 | 98.295-101.533 | [8] | 1.001 (2) | 823 |
| 0x130 | 519529 | 10.027 | 1.232 | 7.796-12.204 | [8] | 9.884 (11) | 45830 |
| 0x131 | 518903 | 10.037 | 1.232 | 7.794-12.208 | [8] | 9.872 (11) | 24925 |
| 0x140 | 518201 | 10.044 | 1.232 | 7.791-12.209 | [8] | 9.859 (11) | 1184 |
| 0x153 | 520203 | 10.316 | 0.778 | 8.09-11.913 | [8] | 9.897 (11) | 1 |
| 0x18f | 521250 | 10.001 | 0.353 | 8.777-11.209 | [8] | 9.916 (11) | 263 |
| 0x1f1 | 260292 | 19.998 | 0.2 | 19.222-20.91 | [8] | 4.953 (6) | 1 |
| 0x260 | 520588 | 10.002 | 0.406 | 8.723-11.27 | [8] | 9.904 (11) | 23972 |
| 0x2a0 | 519930 | 10.004 | 0.462 | 8.634-11.33 | [8] | 9.891 (11) | 108 |
| 0x2b0 | 29840 | 10.008 | 0.281 | 9.144-10.881 | [5] | 9.796 (11) | 50 |
| 0x2c0 | 519834 | 9.991 | 0.301 | 9.054-10.939 | [8] | 9.89 (11) | 2 |
| 0x316 | 521425 | 10.004 | 0.685 | 7.965-12.015 | [8] | 9.92 (11) | 8473 |
| 0x329 | 519026 | 10.003 | 0.533 | 8.553-11.437 | [8] | 9.874 (11) | 152 |
| 0x350 | 519397 | 9.996 | 0.379 | 8.797-11.201 | [8] | 9.881 (11) | 169 |
| 0x370 | 519413 | 10.0 | 0.416 | 8.644-11.369 | [8] | 9.882 (11) | 1 |
| 0x430 | 260970 | 19.999 | 0.169 | 19.508-20.569 | [8] | 4.965 (6) | 1 |
| 0x43f | 519777 | 10.0 | 0.495 | 8.351-11.662 | [8] | 9.889 (11) | 8170 |
| 0x440 | 518348 | 10.0 | 0.496 | 8.515-11.522 | [8] | 9.862 (11) | 1244 |
| 0x4b1 | 260560 | 19.998 | 0.208 | 19.215-20.937 | [8] | 4.957 (6) | 2 |
| 0x4f0 | 259268 | 19.997 | 0.444 | 18.504-21.517 | [8] | 4.94 (6) | 3 |
| 0x545 | 517693 | 10.003 | 0.568 | 8.283-11.679 | [8] | 9.849 (11) | 494 |
| 0x5a0 | 5172 | 999.237 | 0.719 | 996.37-1001.129 | [8] | 1.0 (1) | 1 |
| 0x5a2 | 5176 | 999.412 | 0.843 | 995.787-1001.362 | [8] | 1.0 (1) | 3 |
| 0x5f0 | 103733 | 50.0 | 0.521 | 48.295-51.843 | [2] | 1.981 (3) | 2 |
| 0x690 | 51769 | 99.998 | 1.552 | 91.867-107.676 | [8] | 1.0 (1) | 6 |







