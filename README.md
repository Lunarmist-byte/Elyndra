# Elyndra - AI-Assisted ECU Diagnostic and Calibration System

**Member 3: ECU Calibration, Remapping and Hot Calibration**

Professional-grade implementation of Member 3 deliverables for the AI-assisted ECU diagnostic and calibration system. Provides calibration recommendation, offline simulation, XCP client with guarded write-verify, and recovery/rollback procedures for ECU calibration.

## Project Goal

Develop an AI-assisted ECU diagnostic and calibration system that:
1. Acquires and decodes vehicle CAN data in real time
2. Detects abnormal vehicle and ECU behaviour
3. Identifies probable faults and their root causes
4. Determines whether a fault is calibration-related
5. Recommends and validates suitable calibration changes
6. Demonstrates supported online calibration (hot calibration) on a compatible test ECU
7. Enforces safety, authorization, verification, and recovery mechanisms

**Development principle:** Build and validate the diagnostic system first. Develop calibration and hot-calibration capabilities separately on a compatible bench ECU. Do not apply unvalidated AI-generated calibration changes to a road-going vehicle.

## Repository Structure

```
elyndra/
├── README.md                 # This file
├── LICENSE                   # Project license
├── CHANGELOG.md              # Version history
├── findinfo.md               # Project objectives and team allocation
├── techstack.md              # Technology stack and architecture
├── fault_calibration_mapping.md   # Fault-to-calibration parameter mapping
├── measurement_capabilities.md  # Measurement ranges and data quality
├── calibration_parameters.py   # PID definitions and calibration adjustments
├── calibration_parameters.json # PID definitions (JSON)
├── ecu_reader.py             # CAN/OBD-II reader (Member 1)
├── member3.py                # Member 3 package init
├── calibration.py            # Change + Package data model (versioning, audit)
├── constants.py              # ASAM XCP/UDS cmd IDs, A2L datatypes, ASIL classes
├── exceptions.py             # Custom exception hierarchy
├── recommend.py              # Calibration recommendation engine (ECU-agnostic)
├── simulate.py               # Offline calibration simulation
├── transport.py              # Protocol-agnostic transport abstraction
├── xcp.py                    # XCP client + recovery (guarded write-verify)
├── tests/                    # 27 unit tests (all passing)
│   ├── test_calibration.py
│   ├── test_recommend.py
│   ├── test_simulate.py
│   ├── test_transport.py
│   └── test_config_loading.py
├── cpp/                      # C++ embedded counterpart (latency-less)
│   ├── CMakeLists.txt
│   ├── member3_stub.cpp
│   ├── include/member3.hpp   # Umbrella header
│   ├── include/member3/
│   │   ├── config.h          # Compile-time limits, XCP/UDS constants
│   │   ├── calibration.h     # Change + Package structs
│   │   ├── recommend.h       # RecommendationEngine
│   │   ├── simulate.h        # Simulator with signal coupling
│   │   ├── transport.h       # Transport ABC, VirtualTransport, SocketCanTransport
│   │   └── xcp.h             # XcpClient + RecoveryManager
│   └── examples/
│       └── embedded_example.cpp  # Production integration example
├── can_env/                  # Python virtualenv (pyxcp, python-can, scikit-learn, etc.)
├── EcuBus-Pro/               # Vendored Electron CAN bench tool
└── XCPlite/                  # Vendored ASAM XCP C library (hello_xcp example)
```

## Member 3 Deliverables

| Deliverable | File(s) | Status |
|-------------|---------|--------|
| Target ECU capability & compatibility report | `xcp.py` (discovery), `findinfo.md` | Done |
| Fault-to-calibration parameter mapping | `fault_calibration_mapping.md`, `recommend.py` | Done |
| Calibration recommendation module | `recommend.py` (`Engine`) | Done |
| Offline calibration evaluation/simulation | `simulate.py` (`Simulator`) | Done |
| XCP communication prototype | `xcp.py` (`XcpClient`, `PyxcpTransport`) | Done |
| Bench demonstration of online calibration | `cpp/examples/embedded_example.cpp` | Ready (needs ECU) |
| Calibration verification & recovery | `xcp.py` (`RecoveryManager`), `calibration.py` | Done |

## Safety Boundaries (Honored Throughout)

- **No arbitrary live memory writes** — only discovered A2L characteristics within declared min/max
- **4-gate write authorization**: connected + ECU reports calibration support + authorization + A2L bounds
- **Readback verification** on every write; mismatch triggers rollback
- **Calibration support never assumed** — defaults to `False`, must be explicitly confirmed by ECU
- **Hardware faults rejected** → physical repair required (sensor failure, wiring, compression, etc.)
- **Rate-of-change limits** (`max_delta`) prevent destabilizing step changes
- **Mandatory baseline snapshot** + rollback target for recovery
- **Post-calibration monitoring** flag and window

## Quick Start

### Python (offline-safe, no hardware)

```bash
cd /home/lunarmist/Documents/elyndra
source can_env/bin/activate
pytest tests/ -v              # 27 tests, all passing
python3 -c "
from member3 import Engine
eng = Engine()
eng.load_from_file('my_ecu_map.json')  # ECU-specific A2L-derived config
rec = eng.recommend(diagnosis, current_values)
"
```

### C++ embedded (for bench ECU)

```bash
cd cpp
mkdir build && cd build
cmake .. -DCMAKE_BUILD_TYPE=Release -DBUILD_EXAMPLE=ON
make -j$(nproc)
./member3_embedded_example
```

### Connect to XCPlite `hello_xcp` (virtual XCP ECU)

```bash
# Terminal 1: Build and start the XCP server
cd XCPlite
./build.sh examples
./build/hello_xcp &   # Listens on UDP 5555

# Terminal 2: Connect Member 3
cd /home/lunarmist/Documents/elyndra
source can_env/bin/activate
python3 -c "
from xcp import connect_virtual_xcp_ecu
client = connect_virtual_xcp_ecu(host='localhost', port=5555)
client.discover()
print(f'Connected: {client.info.connected}')
print(f'Calibration support: {client.info.supports_calibration}')
print(f'Characteristics: {[c.name for c in client.characteristics()]}')
client.disconnect()
"
```

## Member Handoffs

| From → To | Interface |
|-----------|-----------|
| Member 2 → Member 3 | Fault category, supporting signals, confidence, `is_calibration_plausible` |
| Member 3 → Member 4 | Candidate calibration package, ECU compatibility, intended effect, validation evidence |
| Member 4 → Member 3 | Authorization decision, constraint violations, required recovery conditions |

## License

This project is publicly viewable for portfolio purposes only. No license is granted for reuse, redistribution, or submission. Contact the author for permission access.

## Standards Alignment

- **ASAM XCP** — calibration/measurement protocol (XCP-on-CAN / XCP-on-Ethernet)
- **ASAM MCD-2 MC / A2L** — calibration description file format
- **ISO 14229-1 UDS** — diagnostic services (Security Access 0x27)
- **ISO 26262** — functional safety (ASIL classes, safe state, monitoring)

## Safety Warning

Do not apply unvalidated AI-generated calibration changes to a road-going vehicle. Hot calibration is only demonstrated on compatible bench ECUs that explicitly support online calibration. Always enforce Member 4 safety authorization before any live ECU write.
