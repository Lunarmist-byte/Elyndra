# Member 3 - Tracking Readme

## Version 4.0 - Professional-Grade Refactor & ECU-Agnostic Design

### Overview

Member 3 has been refactored into professional-grade, ECU-agnostic software with both Python and C++ embedded counterparts. All hardcoded ECU assumptions have been removed. Fault-to-calibration mappings are loaded from ECU-specific configuration files (A2L-derived), not assumed.

### Python Package (Top-Level)

| File | Purpose |
|------|---------|
| `member3.py` | Package init (v2.0.0) |
| `calibration.py` | `Change` + `Package` data model; versioning, ASIL, status lifecycle, JSON audit |
| `constants.py` | ASAM XCP/UDS cmd IDs, error codes, A2L datatype table, ASIL classes |
| `exceptions.py` | Custom exception hierarchy (`SafetyError`, `TransportError`, `XcpError`, etc.) |
| `recommend.py` | `Engine`: ECU-agnostic fault→candidate engine; pluggable map via JSON/config |
| `simulate.py` | `Simulator`: offline evaluation with signal coupling, side-effects, rate limits |
| `transport.py` | `Transport` ABC + `VirtualTransport` + `PyxcpTransport` + `SocketCanTransport` + CRC-16 |
| `xcp.py` | `XcpClient` (guarded write-verify), `RecoveryManager` (snapshot/rollback) |

### Tests (27, all passing)

| File | Purpose |
|------|---------|
| `tests/test_calibration.py` | Change/Package data model, lifecycle, JSON roundtrip |
| `tests/test_recommend.py` | Recommendation engine, hardware fault rejection |
| `tests/test_simulate.py` | Offline simulation, rate limits, side-effects |
| `tests/test_transport.py` | VirtualTransport, CRC-16 |
| `tests/test_config_loading.py` | ECU-agnostic config loading (dict/JSON string/JSON file) |

### C++ Embedded Library

| File | Purpose |
|------|---------|
| `cpp/CMakeLists.txt` | CMake build (static lib + optional example) |
| `cpp/member3_stub.cpp` | Translation unit for static lib |
| `cpp/include/member3.hpp` | Umbrella header |
| `cpp/include/member3/config.h` | Compile-time limits, XCP/UDS constants, ASIL, M3Error |
| `cpp/include/member3/calibration.h` | `Change`/`Package` structs, CRC32, `now_ns()` |
| `cpp/include/member3/recommend.h` | `RecommendationEngine`, default hardware faults |
| `cpp/include/member3/simulate.h` | `Simulator` with signal coupling + side-effects |
| `cpp/include/member3/transport.h` | `Transport` ABC, `VirtualTransport`, `SocketCanTransport`, CRC-16 |
| `cpp/include/member3/xcp.h` | `XcpClient` + `RecoveryManager` (write-verify-rollback) |
| `cpp/examples/embedded_example.cpp` | Production integration example |

### Key Changes from V3.x

#### Added
- **ECU-agnostic design** - No hardcoded fault→calibration mappings; load from A2L/config
- **Pydantic v2 data model** - Field validation, ASIL classes, status lifecycle
- **Pluggable recommendation engine** - `load_from_config()`, `load_from_json()`, `load_from_file()`
- **Adaptive timeouts** - Per-operation timeouts for connect/upload/download/daq
- **ECU identification probing** - GET_ID / UDS-equivalent at connect time
- **Characteristic CRUD** - `add_characteristic()`, `remove_characteristic()` for ECUs without A2L
- **C++ embedded library** - Header-based, zero dynamic allocation, no exceptions/RTTI
- **27 unit tests** - All passing
- **License and safety notices** - Throughout all modules

#### Changed
- **DEFAULT_MAP is now empty** - No calibration parameters assumed; must be loaded per-ECU
- **DEFAULT_HARDWARE_FAULTS** - ECU-agnostic sensor/wiring/mechanical classes
- **File layout** - Top-level Python modules instead of nested package
- **Transport timeouts** - Now configurable per operation type
- **XcpClient.write()** - Accepts optional per-call timeout override

#### Removed
- `demo.py` - Demo script (replaced by tests + C++ example)
- `run.sh` - Run script
- `MEMBER3_RUN.md` / `MEMBER3_TUTORIAL.md` - Replaced by README.md
- Hardcoded calibration parameter values (temp_offset, fuel_injector_scaling, etc.)

### Safety

- No arbitrary live memory writes — only discovered A2L characteristics within declared min/max
- 4-gate write authorization: connected + ECU supports calibration + authorization + A2L bounds
- Readback verification on every write; mismatch triggers rollback
- Calibration support defaults to `False` — never assumed
- Hardware faults rejected → physical repair required
