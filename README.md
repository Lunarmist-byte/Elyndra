# ELYNDRA
## AI-Assisted ECU Diagnostic and Calibration System

Elyndra is a project focused on acquiring and processing vehicle CAN (Controller Area Network) data, identifying abnormal communication behaviour, supporting ECU diagnostics, and providing a foundation for safe ECU calibration.

The project follows a modular architecture so that CAN acquisition, AI-based diagnosis, calibration, and safety mechanisms can be developed and integrated independently.

---

## 1. Member 1 – CAN Data Acquisition and Processing

**Objective:** Develop a reliable CAN data acquisition and preprocessing subsystem.

### Main responsibilities

- Read CAN frames from datasets and CAN interfaces.
- Capture and process CAN messages.
- Validate CAN frames and timestamps.
- Filter CAN messages using CAN IDs.
- Decode CAN signals using DBC files.
- Standardize decoded signal information.
- Monitor signal quality and message availability.
- Detect duplicate, delayed, missing, and out-of-order messages.
- Store and replay CAN traffic.
- Calculate basic traffic and signal features.
- Support virtual CAN testing and future hardware integration.

## 2. Project Structure

```text
Elyndra/
│
├── benchmarks/                 # Performance benchmark scripts
├── data/                       # Local CAN datasets (not tracked by Git)
├── dbc/                        # CAN database files
├── ecu_configs/                # ECU configuration profiles
├── features/                   # Generated feature files
├── logs/                       # Generated CAN logs (not tracked by Git)
├── member2_handoff/            # Feature datasets and handoff material
├── module1_can_acquisition/    # Main CAN acquisition implementation
│   ├── acquisition/
│   ├── configuration/
│   ├── core/
│   ├── datasets/
│   ├── decoding/
│   ├── features/
│   ├── logging_replay/
│   ├── monitoring/
│   └── processing/
├── tests/                      # Regression tests
├── tools/                      # Project utilities
│   └── analysis/
│
├── can_decoder.py
├── can_reader.py
├── can_pipeline.py
├── can_filter.py
├── can_validator.py
├── can_frame.py
├── can_logger.py
├── can_replay.py
├── can_statistics.py
├── can_feature_extractor.py
├── can_message_watchdog.py
├── ecu_config_manager.py
├── csv_reader.py
├── hcrl_reader.py
├── hcrl_attack_reader.py
├── live_can_reader.py
├── signal_quality_monitor.py
├── signal_standardizer.py
│
├── run_module1_tests.py
├── FEATURE_DATA_GUIDE.md
├── PERFORMANCE_REPORT.md
├── README.md
└── .gitignore
```

## 3. Technology Stack

- Python
- python-can
- cantools
- DBC-based CAN signal decoding
- Virtual CAN testing
- CSV and text-based CAN datasets
- Git and GitHub
- VS Code

## 4. Dataset Information

The project uses the HCRL Car-Hacking Dataset for CAN traffic processing and evaluation.

Dataset source:

https://ocslab.hksecurity.net/Datasets/car-hacking-dataset/

The downloaded datasets include:

- Normal CAN traffic
- DoS attack traffic
- Fuzzy attack traffic
- RPM attack traffic
- Gear attack traffic

Place the downloaded dataset files inside the local `data/` directory.

**Important:** The HCRL R/T labels represent normal and injected CAN traffic. They do not directly represent mechanical ECU faults.

## 5. Installation

Install the project dependencies:

```bash
python -m pip install -r requirements.txt
```

See `docs/GENERAL_CAN_INPUT.md` for supported CSV layouts, timestamp-unit
configuration, payload representations, and input-format limitations.

Verify the CAN libraries:

```bash
python -c "import can, cantools; print('CAN libraries working successfully!')"
```

## 6. Running Regression Tests

From the Elyndra project root:

```bash
python run_module1_tests.py
```

The selected regression suite checks:

- CAN frame validation
- CAN decoding and DBC integration
- ECU configuration
- Signal standardization
- Signal quality monitoring
- Watchdog operation
- Virtual CAN acquisition
- Buffer overflow handling
- Pipeline integration

## 7. Performance Benchmarks

Run the benchmarks from the project root.

### CAN pipeline benchmark

```bash
python benchmarks/benchmark_can_pipeline.py
```

### Per-frame software timing benchmark

```bash
python benchmarks/benchmark_can_latency.py
```

### Five-dataset benchmark

```bash
python benchmarks/benchmark_all_datasets.py
```

These benchmarks measure offline software processing performance. They do not establish physical CAN-bus latency or hard real-time hardware performance.

## 8. Current Development Status

Member 1's implementation has completed the following verification stages:

- CAN dataset reading and processing.
- Configurable generic CSV ingestion for different column layouts and common
  hexadecimal payload representations.
- CAN frame validation.
- DBC decoding infrastructure.
- ECU profile integration.
- Signal standardization.
- Signal quality monitoring.
- CAN message watchdog.
- Virtual CAN integration tests.
- Five-dataset performance benchmark.
- Selected regression suite: 20 passed, 0 failed, 0 missing in the previously run suite; four additional selected checks are now included.

The current five-dataset benchmark processed 17,558,346 frames with an overall measured throughput of approximately 66,370.92 frames per second on the tested computer.

These are development-machine offline processing results, not vehicle hardware performance guarantees.

## 9. Important Limitations and Safety

- The currently available DBC files are synthetic test fixtures and are not verified profiles for a specific real vehicle.
- Unknown CAN IDs are preserved as raw traffic when they cannot be decoded.
- Repeated CAN messages may be legitimate and should not automatically be classified as attacks or faults.
- HCRL injected-traffic labels should not be interpreted as mechanical fault labels.
- Virtual CAN tests do not prove physical vehicle compatibility.
- Real vehicle acquisition should initially operate in listen-only mode.
- Calibration changes must be independently validated and authorized before use.
- Unvalidated AI-generated calibration changes must never be applied to a road-going vehicle.

## 10. Future Development

- Integrate compatible physical CAN hardware.
- Validate acquisition using real vehicle CAN traffic.
- Improve vehicle-specific DBC and ECU profile support.
- Integrate Member 2's AI-based anomaly detection.
- Integrate calibration and safety modules.
- Perform end-to-end system testing on an authorized ECU bench.

---

**Project:** Elyndra – AI-Assisted ECU Diagnostic and Calibration System  
**Current focus:** Member 1 – CAN Data Acquisition and Processing