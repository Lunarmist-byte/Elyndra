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
