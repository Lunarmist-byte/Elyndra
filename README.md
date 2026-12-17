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
