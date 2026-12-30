# Elyndra

CAN bus security and safety pipeline for automotive intrusion detection, fault
diagnosis, calibration, and rollback safety.

## Quick start

Python 3.10+ is recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Raw HCRL Car-Hacking data is not committed (about 913 MB). Download it from
the official HCRL page:

<https://ocslab.hksecurity.net/Datasets/car-hacking-dataset>

Place `DoS_dataset.csv`, `Fuzzy_dataset.csv`, `RPM_dataset.csv`,
`gear_dataset.csv`, and `normal_run_data.txt` in `data/`, then run:

```bash
./run_pipeline.sh data data/normal_run_data.txt
```

Generated frames, windows, reports, and models are written under `data/`,
`reports/`, and `models/`.

## Tests

```bash
pytest -q
python run_module1_tests.py
python tools/run_mock_data_tests.py
```

## Project layout

- `src/` - parsing, window features, rule engine, anomaly detectors, safety
- `module1_can_acquisition/` - CAN readers, pipeline, decoding, logging, monitoring
- `tests/` - unit and integration tests
- `benchmarks/` - dataset, pipeline, and latency benchmarks
- `tools/` - analysis and helper scripts
- `docs/` - design notes and reports
- `project_clean.tex` / `project_clean.pdf` - project presentation

## License

This project is publicly viewable for portfolio purposes only. No license is
granted for reuse, redistribution, or submission. Contact the author for
permission access.
