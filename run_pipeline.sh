#!/usr/bin/env bash
# Linux pipeline runner. Usage: ./run_pipeline.sh /path/to/raw_csv_dir
# Expects DoS_dataset.csv, Fuzzy_dataset.csv, RPM_dataset.csv, gear_dataset.csv in that directory.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
RAW="${1:?usage: $0 /path/to/raw_csv_dir}"
mkdir -p data/frames
python3 src/parse_can.py "$RAW/DoS_dataset.csv"   data/frames/dos.npz
python3 src/parse_can.py "$RAW/Fuzzy_dataset.csv" data/frames/fuzzy.npz
python3 src/parse_can.py "$RAW/RPM_dataset.csv"   data/frames/rpm.npz
python3 src/parse_can.py "$RAW/gear_dataset.csv"  data/frames/gear.npz
python3 src/make_windows.py
python3 src/normal_profile.py
