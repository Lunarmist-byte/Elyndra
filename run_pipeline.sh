#!/usr/bin/env bash
# Linux pipeline runner (steps 2-5: parse, windows, normal profile, rule evaluation, anomaly detection).
# Usage: ./run_pipeline.sh /path/to/raw_csv_dir [/path/to/normal_run_data.txt]
# Needs DoS_dataset.csv, Fuzzy_dataset.csv, RPM_dataset.csv, gear_dataset.csv in the directory.
# The optional second argument is the extracted attack-free text log (7z x normal_run_data.7z).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

RAW="${1:-}"
NORMAL="${2:-}"
if [[ -z "$RAW" || "$RAW" == "-h" || "$RAW" == "--help" ]]; then
  sed -n '2,6p' "$0"; exit 1
fi
for f in DoS_dataset.csv Fuzzy_dataset.csv RPM_dataset.csv gear_dataset.csv; do
  [[ -f "$RAW/$f" ]] || { echo "missing $RAW/$f" >&2; exit 1; }
done

mkdir -p data/frames
python3 src/parse_can.py "$RAW/DoS_dataset.csv"   data/frames/dos.npz
python3 src/parse_can.py "$RAW/Fuzzy_dataset.csv" data/frames/fuzzy.npz
python3 src/parse_can.py "$RAW/RPM_dataset.csv"   data/frames/rpm.npz
python3 src/parse_can.py "$RAW/gear_dataset.csv"  data/frames/gear.npz
if [[ -n "$NORMAL" ]]; then
  [[ -f "$NORMAL" ]] || { echo "missing $NORMAL" >&2; exit 1; }
  python3 src/parse_can.py "$NORMAL" data/frames/normal.npz --format normal_txt
fi
python3 src/make_windows.py
python3 src/normal_profile.py
python3 src/eval_rules.py
python3 src/train_anomaly.py
python3 src/make_sample_reports.py
if [[ -n "$NORMAL" ]]; then python3 src/eval_independent.py; fi
for f in "$RAW"/*.dbc; do [[ -f "$f" ]] && DBCS="${DBCS:-} $f"; done
[[ -n "${DBCS:-}" ]] && python3 src/dbc_check.py $DBCS || true
