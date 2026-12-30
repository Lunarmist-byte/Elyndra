# Changelog

## [4.0] - 2026-12-17 - Professional-Grade Refactor & ECU-Agnostic Design

### Added
- Pydantic v2 data model (`Change`, `Package`) with field validation, ASIL classes, status lifecycle
- Pluggable recommendation engine with ECU-agnostic fault→candidate mapping
- Config loading from JSON dict, JSON string, and JSON file (`load_from_config`, `load_from_json`, `load_from_file`)
- Candidate validation on registration (bounds, default value, confidence range)
- Adaptive per-operation timeouts for XCP connect/upload/download/daq
- ECU identification probing (GET_ID / UDS-equivalent) at connect time
- Characteristic CRUD (`add_characteristic`, `remove_characteristic`) for ECUs without A2L
- C++ embedded library (header-based, zero dynamic allocation, no exceptions/RTTI)
- C++ build with `-Wall -Wextra -Wpedantic -Werror -fno-exceptions -fno-rtti -ffunction-sections -Wl,--gc-sections`
- 27 unit tests (all passing)
- License file and safety notices throughout all modules

### Changed
- **DEFAULT_MAP is now empty** — No calibration parameters assumed; must be loaded per-ECU from A2L/config
- **DEFAULT_HARDWARE_FAULTS** — ECU-agnostic sensor/wiring/mechanical classes (configurable)
- **File layout** — Top-level Python modules instead of nested package
- **Transport timeouts** — Configurable per operation type (`connect`, `upload`, `download`, `daq`)
- **XcpClient.write()** — Accepts optional per-call timeout override
- **XcpClient.connect()** — Probes ECU ID and calibration support; never assumes support
- **Simulator coupling** — Fully injectable via `add_coupling()`; no hardcoded signal model

### Removed
- `demo.py` — Demo script (replaced by tests + C++ embedded example)
- `run.sh` — Run script
- `MEMBER3_RUN.md` / `MEMBER3_TUTORIAL.md` — Replaced by README.md
- Hardcoded calibration parameter values (temp_offset, fuel_injector_scaling, etc.)

### Fixed
- XCP transport config now builds generically for pyxcp (CAN/Ethernet)
- C++ build with strict warnings treated as errors

## [3.1] - 2026-12-11

### Added
- Full ECU type generalization - auto-detect ECU type from ID patterns
- Data-derived safety limits - limits computed from observed data using adaptation factors
- No hardcoded safety limit values
- Automatic unit detection (RPM, km/h, °C, %, g/s, V)
- ECU type detection heuristics (xcp_ecu, modern_ecu, generic_ecu, etc.)
- Simplified XCPlite parser with cleaner logic
- Fixed virtual ECU safety status display
- Integer key consistency throughout the codebase

### Changed
- Safety limits now data-derived instead of hardcoded
- Adaptation factors: rpm=1.3, speed=1.3, temp=1.1, load=1.2, default=1.25
- Improved ECU type detection heuristics
- Fixed key format consistency (integer vs hex string keys)

### Fixed
- Virtual ECU safety status display
- XCPlite parser key format handling
- Integer vs hex string key consistency across all functions

## [3.0] - 2026-12-11

### Added
- XCPlite/EcuBus-Pro interface support
- 13+ ISI/multi-ECU PID variants beyond standard OBD-II
- `--logfile` argument for XCPlite interface
- Enhanced `print_report()` with live sensor readings and safety status

### Fixed
- Virtual interface DTC byte conversion
- XCPlite parser timestamp extraction
- PID decode function index lookups

### Removed
- Hardcoded safety limits (moved to data-derived approach)

## [1.0] - Initial Release
- Virtual ECU simulator
- SocketCAN interface
- Standard OBD-II PID definitions (0x01-0x41)
- Basic DTC decoding
