# Member 3 Tutorial — ECU Calibration & Hot Calibration

**Project:** Elyndra — AI-Assisted ECU Diagnostic and Calibration System  
**Member:** 3 — ECU Calibration, Remapping and Hot Calibration  
**Status:** Implemented (offline-safe demo; live XCP + CAN observation ready)

---

## 1. What this tutorial covers

By the end of this tutorial you will be able to:

1. Run the Member 3 calibration demo end-to-end (offline, no hardware).
2. Connect to the XCPlite `hello_xcp` virtual ECU over XCP-on-Ethernet.
3. Observe EcuBus-Pro CAN traffic read-only via SocketCAN.
4. Understand every module and how it maps to the Member 3 deliverables.
5. Apply the safety model (authorization, bounds, readback, rollback) before any live write.
6. Extend the fault→calibration mapping for new use cases.

> **Scope boundary (Member 3):** Do not assume every ECU supports hot calibration or calibration-page switching. Do not perform arbitrary live memory writes. If the selected ECU does not support online calibration, document the limitation and demonstrate using the development ECU (`hello_xcp`) or simulator. Never apply unvalidated AI-generated calibration changes to a road-going vehicle.

---

## 2. Member 3 deliverables — implementation status

| Deliverable | File(s) | Status |
|---|---|---|
| Target ECU capability & compatibility report | `MEMBER3_RUN.md`, `xcp.py` (discovery) | Done |
| Fault→calibration parameter mapping | `recommend.py` (`DEFAULT_MAP`) | Done |
| Calibration recommendation module | `recommend.py` (`Engine`) | Done |
| Offline calibration evaluation/simulation | `simulate.py` (`Simulator`) | Done |
| XCP communication prototype | `xcp.py` (`XcpClient`, `PyxcpTransport`) | Done |
| Bench demonstration of supported online calibration | `demo.py` (`--run-xcp --authorize`) | Ready (needs `hello_xcp`) |
| Calibration verification & recovery procedure | `xcp.py` (`RecoveryManager`), `calibration.py` | Done |

---

## 3. Repository layout (Member 3 files)

```
elyndra/
├── calibration.py        # Change + Package data model (bounds, ASIL, JSON audit)
├── constants.py          # ASAM XCP/UDS cmd IDs, error codes, A2L datatypes, ASIL
├── recommend.py          # Engine: fault -> bounded calibration candidates
├── simulate.py           # Simulator: signal coupling, rate limits, side-effects
├── transport.py          # Transport ABC + Virtual/Pyxcp/SocketCan transports + CRC-16
├── xcp.py                # XcpClient + RecoveryManager + connect helpers
├── demo.py               # Self-check demo (offline + optional live XCP/CAN)
├── run.sh                # One-command build + run orchestrator
├── MEMBER3_RUN.md        # Operator runbook
├── calibration_parameters.py   # Pre-existing PID definitions (kept untouched)
├── ecu_reader.py         # Pre-existing CAN/OBD-II reader (Member 1)
├── fault_calibration_mapping.md # Pre-existing mapping doc
├── measurement_capabilities.md # Pre-existing measurement doc
├── XCPlite/              # Vendored ASAM XCP stack (hello_xcp example)
└── EcuBus-Pro/           # Vendored CAN bench tool (Linux: simulate/slcan only)
```

Pre-existing files (`calibration_parameters.py`, `ecu_reader.py`, `fault_calibration_mapping.md`, `measurement_capabilities.md`) were **not modified** — Member 3 builds on top of them.

---

## 4. Prerequisites

| Requirement | Detail |
|---|---|
| Python 3.10+ | Used for all Member 3 code |
| `can_env/` virtualenv | Contains `pyxcp`, `python-can`, `cantools`, `scikit-learn`, `pydantic`, etc. |
| CMake + compiler | Only needed to build XCPlite `hello_xcp` |
| Linux | SocketCAN (`vcan0`) and XCP-on-Ethernet (UDP) tested on Pop!_OS/Ubuntu |

Activate the environment:

```bash
cd /home/lunarmist/Documents/elyndra
source can_env/bin/activate
```

Or call binaries directly: `can_env/bin/python demo.py`.

---

## 5. Running the demo

### 5.1 Offline self-check (always safe, no hardware)

```bash
cd /home/lunarmist/Documents/elyndra
python3 demo.py
```

**What happens:**
1. **Recommendation** — Member 2-style fault diagnoses are turned into bounded calibration candidates.
2. **Package** — A versioned `calibration.Package` is created with a baseline snapshot.
3. **Authorization (simulated)** — Member 4 safety gate approves the package.
4. **Offline simulation** — Changes are applied to a signal model; validation criteria and side-effects are checked.
5. **Recovery** — Write-verify rollback is exercised on a virtual transport.
6. **XCP readiness** — Transports are probed; `pyxcp` degrades gracefully if absent.

**Expected output:** recommendations with bounds/ASIL, package JSON, simulation PASS/FAIL per criterion, rollback result, XCP transport status.

### 5.2 Connect to XCPlite `hello_xcp` (virtual XCP ECU)

`XCPlite/examples/hello_xcp` is a virtual XCP server over **UDP port 5555**. It exposes three calibration characteristics matching `XCPlite/hello_xcp_V2.3.a2l`:

| Characteristic | Type | Range | Unit |
|---|---|---|---|
| `params.counter_max` | U16 | 0..65535 | — |
| `params.delay_us` | U32 | 0..500000 | us |
| `params.flow_rate` | F32 | 0..2 | m3/h |

#### Step A — Build the XCP server

```bash
cd /home/lunarmist/Documents/elyndra/XCPlite
./build.sh examples
```

This produces `build/hello_xcp`.

#### Step B — Start the server (background terminal)

```bash
cd /home/lunarmist/Documents/elyndra/XCPlite
./build/hello_xcp
```

Confirm it starts and listens on UDP 5555.

#### Step C — Connect Member 3 (read-only discovery + read)

```bash
cd /home/lunarmist/Documents/elyndra
python3 demo.py --run-xcp --host localhost --port 5555
```

This connects, discovers characteristics from the A2L, reads `params.counter_max`, and reports `supports_calibration`. **No write happens yet.**

#### Step D — Hot-calibration write (DANGER — requires authorization)

```bash
python3 demo.py --run-xcp --host localhost --port 5555 --authorize
```

Write to `params.counter_max` is attempted **only** when all four gates hold:
1. ECU connected
2. ECU reports `supports_calibration == True` (never assumed)
3. `--authorize` passed (Member 4 authorization)
4. Target is a discovered A2L characteristic within declared min/max

Every write is verified by readback; mismatch → rollback. If the ECU does not report calibration support, the write path is blocked with a clear error.

### 5.3 Observe EcuBus-Pro CAN read-only (vcan0)

EcuBus-Pro on Linux exposes the `simulate` and `slcan` CAN vendors. Member 3 can observe that bus read-only — **no calibration writes through SocketCAN.**

```bash
sudo ip link add vcan0 type vcan
sudo ip link set vcan0 up
```

Start EcuBus-Pro, select the `simulate` vendor on `vcan0`, begin logging. Then:

```bash
python3 demo.py --observe-can --can-channel vcan0
```

Reads up to 10 frames and stops (Ctrl-C to stop earlier). Calibration support is `False` on this transport — use the XCP client (Step 5.2) for writes.

### 5.4 One-command run script

```bash
chmod +x run.sh

# Offline only:
./run.sh

# Build + connect to XCPlite (no write):
./run.sh --build-xcp --run-xcp

# Build + connect + authorize write path:
./run.sh --build-xcp --run-xcp --authorize

# Observe EcuBus-Pro CAN on vcan0 (read-only):
sudo ip link add vcan0 type vcan && sudo ip link set vcan0 up
./run.sh --observe-can
```

`run.sh` options:

| Option | Meaning |
|---|---|
| `--build-xcp` | Build XCPlite `hello_xcp` before running |
| `--run-xcp` | Connect to XCP server |
| `--host` / `--port` | XCP server host:port (default localhost:5555) |
| `--observe-can` | Observe SocketCAN read-only |
| `--can-channel` | SocketCAN channel (default vcan0) |
| `--authorize` | DANGER: enable Member 3 calibration write path |
| `--help` | Show help |

---

## 6. Module walkthrough

### 6.1 `constants.py` — automotive protocol constants

Defines ASAM XCP command IDs, UDS service IDs, error codes, A2L datatype table, and ISO 26262 ASIL classes. These make Member 3 protocol-accurate:

- XCP: `CONNECT`, `DISCONNECT`, `UPLOAD`, `DOWNLOAD`, `SHORT_UPLOAD/DOWNLOAD`, `SET/GET_CAL_PAGE`, `UNLOCK`, `BUILD_CHECKSUM`
- UDS: `SECURITY_ACCESS 0x27`, `REQUEST_DOWNLOAD/UPLOAD`, `ROUTINE_CONTROL`
- A2L datatypes: `UBYTE`, `U16`, `U32`, `FLOAT32_IEEE`, etc. with struct format, size, signedness, and absolute min/max
- ASIL: `ASIL_A`..`ASIL_D`, `QM`

### 6.2 `calibration.py` — versioned calibration package

**`Change`** — a single calibration adjustment:
- `parameter`, `adjustment_type` (`shift`/`scale`/`target`/`offset`/`additive`/`reset`)
- `old_value` → `new_value`, `unit`, `min`/`max` bounds
- `asil` class, `rationale`, `validation_criteria`, `confidence`
- `safety_ok`, `max_delta` (rate-of-change limit), `readback_ok`
- `__post_init__` validates bounds, ASIL class, confidence range

**`Package`** — versioned, auditable record:
- `version`, `timestamp`, `ecu_id`, `fault_category`
- `baseline_snapshot` (mandatory pre-change values for rollback)
- `changes: list[Change]`, `status` (`proposed`/`approved`/`rejected`/`applied`/`rolled_back`)
- `safety_checks`, `authorizations`, `validation_result`, `rollback_target`
- JSON `save_json`/`load_json` for audit traceability
- `approve()` / `reject()` / `mark_applied()` / `mark_rolled_back()` enforce one-way status transitions

### 6.3 `recommend.py` — calibration recommendation engine

**`Engine`** consumes a Member 2 diagnosis dict and emits bounded candidates:

```python
rec = eng.recommend({
    "fault_category": "lean_condition",
    "confidence": 0.81,
    "is_calibration_plausible": True,
    "supporting_signals": {"0x0A": 12.0, "0x01": 70.0},
}, current_values={"fuel_injector_scaling": 1.0, ...})
```

Safety rules:
- Hardware / non-calibration faults (`temperature_sensor_failure`, `compression_loss`, `wiring_fault`, etc.) → **rejected outright** (physical repair required)
- If `is_calibration_plausible == False` → rejected
- No mapping for fault → rejected
- Each candidate clamped to `[min, max]` **and** `max_delta` step limit from current value
- `register()` / `mark_hardware()` let you extend the map without editing code

### 6.4 `simulate.py` — offline calibration simulation

**`Simulator`** applies changes to a signal model:
- Applies primary changes with `max_delta` clamping
- Models signal coupling (e.g. `fuel_injector_scaling` nudges `air_fuel_ratio_target`)
- Flags side-effects on non-target parameters (Member 4 review)
- Returns PASS/FAIL per validation criterion + deltas + side-effects

No ECU is touched. Use this to catch cross-parameter regressions before any authorized write.

### 6.5 `transport.py` — protocol-agnostic bus abstraction

**`Transport` ABC** with `connect()`, `disconnect()`, `read_raw()`, `write_raw()`, `supports_calibration()`.

Concrete implementations:

| Transport | Protocol | Writes? | Use case |
|---|---|---|---|
| `VirtualTransport` | in-memory | opt-in | Offline self-check, CI, bench sim |
| `PyxcpTransport` | XCP-on-CAN / XCP-on-Ethernet (pyxcp) | gated | Live XCP ECU (`hello_xcp`) |
| `SocketCanTransport` | raw SocketCAN (Linux) | **never** | Read-only CAN observation (EcuBus-Pro source) |

`crc16_ccitt()` — CRC-16/CCITT-FALSE used by XCP checksum and some UDS services.

All transports degrade gracefully: missing library or bus failure → `connected=False` + error, no crash.

### 6.6 `xcp.py` — XCP client + recovery

**`XcpClient`** works over any `Transport`:
- `connect()` — normalizes to `ConnectionInfo`; probes `getSlaveID()` / `getCommModeInfo()` (best-effort)
- `discover()` — parses A2L for calibration characteristics (read-only)
- `read()` — read a characteristic (always allowed when connected)
- `write(name, value, authorized=False)` — **four gates**: connected + `supports_calibration` + `authorized=True` + A2L bounds; then readback-verified
- `unlock()` — models XCP seed/key (UDS 0x27); never guesses a key, requires `seed_key_provider`
- `get_cal_page()` / `set_cal_page()` — explicit calibration page switching
- `start_daq()` / `stop_daq()` / `read_daq()` — measurement acquisition

**`RecoveryManager`**:
- `snapshot(package, current_values)` — records mandatory baseline
- `rollback(package, authorized=False)` — write-verify restores baseline via XCP if available; otherwise records intent for manual documented recovery

**Helpers** (added for this tutorial):
- `connect_virtual_xcp_ecu(host, port, a2l_path)` — connect to XCPlite `hello_xcp`
- `observe_can_bus(channel)` — open SocketCAN read-only

---

## 7. Safety model (live-automobile boundary)

Every live-write path is gated by **four independent conditions**:

```
1. ECU connected
2. ECU explicitly reports supports_calibration == True   (never assumed)
3. Caller passed authorized=True                          (Member 4 gate)
4. Target is a discovered A2L characteristic within [min, max]
```

Additional safeguards:
- **Readback verification** on every write; mismatch → rollback
- **No arbitrary memory writes** — only discovered A2L characteristics
- **Rate-of-change (`max_delta`) limits** per parameter
- **ASIL class** per change; Member 4 sets the authorization ASIL
- **Baseline snapshot mandatory** before any change; rollback target immutable
- **Status lifecycle** one-way: `proposed → approved → applied → rolled_back`; rejected packages cannot be re-applied
- **Seed/Key** modeled but ECU algorithm supplied by integrator — never guessed
- **Post-calibration monitoring** flag (`monitoring_window_seconds`)

> Do not connect `XcpClient` to a road-going ECU until Member 4 has authorized the specific package and a tested recovery procedure exists.

---

## 8. Member handoffs

| From → To | What Member 3 provides/consumes |
|---|---|
| Member 2 → Member 3 | Consumes: fault category, supporting signals, confidence, `is_calibration_plausible` |
| Member 3 → Member 4 | Provides: candidate calibration package, ECU compatibility info, intended effect, validation evidence |
| Member 4 → Member 3 | Consumes: authorization decision, constraint violations, required recovery conditions |

Member 3's `Engine.recommend(diagnosis, current_values)` returns a `Recommendation`; `candidate.to_change()` produces a `calibration.Change` for the `Package` sent to Member 4.

---

## 9. Extending / customizing

### 9.1 Add a new fault→calibration mapping

```python
from recommend import Engine

eng = Engine()
eng.register("idle_speed_hunt", [
    {
        "parameter": "idle_speed_setpoint",
        "adjustment_type": "setpoint",
        "unit": "RPM",
        "default": 800.0,
        "min": 600.0,
        "max": 1200.0,
        "asil": "ASIL_B",
        "max_delta": 50.0,
        "rationale": "Adjust idle speed target to eliminate hunting.",
        "validation": ["Stable idle RPM", "No P0505/P0506 DTCs"],
    },
])
rec = eng.recommend({"fault_category": "idle_speed_hunt", "confidence": 0.85,
                     "is_calibration_plausible": True, "supporting_signals": {}})
```

### 9.2 Load mappings from a config file (production)

```python
import json
from recommend import Engine

with open("fault_calibration_config.json") as f:
    config = json.load(f)

eng = Engine(map_data=config["fault_map"],
             hardware_faults=set(config["hardware_faults"]))
```

### 9.3 Add a new transport

Subclass `transport.Transport` and implement `connect()`, `disconnect()`, `read_raw()`, `write_raw()`. Pass it to `XcpClient(transport=my_transport)`.

### 9.4 Wire Member 4 authorization (production)

Replace the simulated `pkg.approve(...)` in `demo.py` with a call to Member 4's safety gate service, passing `authorized_by`, `checks`, and `asil`. Only after approval should `XcpClient.write(..., authorized=True)` be called.

---

## 10. Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: No module named 'pyxcp'` | Using system `python3` instead of `can_env` | Use `can_env/bin/python demo.py` |
| `XCP connect failed` | `hello_xcp` not running or wrong port | Build and start `./build/hello_xcp` on UDP 5555 |
| `supports_calibration=False` | ECU did not report calibration support | Write path blocked; normal and expected until ECU evidence confirmed |
| `Could not open SocketCAN channel 'vcan0'` | Interface not up or python-can missing | `sudo ip link set vcan0 up`; activate `can_env` |
| `Cannot approve package in status 'applied'` | Lifecycle violation | Re-create package; status transitions are one-way |

---

## 11. Files created/modified by this tutorial

**New:**
- `calibration.py`, `constants.py`, `recommend.py`, `simulate.py`, `transport.py`, `xcp.py`, `demo.py`, `run.sh`, `MEMBER3_RUN.md`

**Superseded (deleted):**
- `calibration_recommendation.py`, `calibration_package.py`, `calibration_simulator.py`, `recovery.py`, `xcp_client.py`, `member3_demo.py`

**Untouched (pre-existing, Member 1/2/4 foundation):**
- `calibration_parameters.py`, `ecu_reader.py`, `fault_calibration_mapping.md`, `measurement_capabilities.md`, `findinfo.md`, `techstack.md`, `README_tracking.md`, `CHANGELOG.md`

**Vendored (external, not modified):**
- `XCPlite/` — ASAM XCP C library + `hello_xcp` example
- `EcuBus-Pro/` — Electron CAN bench tool

---

## 12. Next steps (Member 3 → Member 4 boundary)

1. Wire Member 4's authorization/safety gate in front of `XcpClient.write(..., authorized=True)`.
2. Connect a compatible bench ECU that explicitly reports XCP calibration support.
3. Demonstrate the full hot-calibration loop: diagnose → recommend → authorize → write-verify → monitor → rollback on failure.
4. Document any ECU that does **not** support online calibration (per scope boundary).
