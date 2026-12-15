# Member 3 — Runbook (ECU Calibration & Hot Calibration)

Applies to: `calibration.py`, `recommend.py`, `simulate.py`, `transport.py`,
`xcp.py`, `demo.py`, `run.sh`

## 1. Offline self-check (always safe, no hardware)

```bash
cd /home/lunarmist/Documents/elyndra
can_env/bin/python demo.py
```

Runs the full Member 3 flow against a **virtual ECU** (in-memory transport):
- Recommendation (fault → bounded calibration candidates)
- Package + version tracking (JSON audit)
- Offline simulation (signal coupling + side-effects)
- Write-verify rollback on virtual transport
- XCP transport readiness (pyxcp degrades gracefully if absent)

No live ECU is touched. No calibration write happens.

## 2. Connect to XCPlite `hello_xcp` (virtual XCP-on-Ethernet ECU)

`XCPlite/examples/hello_xcp` is a virtual XCP server over UDP port **5555**.
It exposes calibration characteristics matching `XCPlite/hello_xcp_V2.3.a2l`:

| Characteristic | Type | Range | Unit |
|---|---|---|---|
| `params.counter_max` | U16 | 0..65535 | — |
| `params.delay_us` | U32 | 0..500000 | us |
| `params.flow_rate` | F32 | 0..2 | m3/h |

### Step A — Build the XCP server

```bash
cd /home/lunarmist/Documents/elyndra/XCPlite
./build.sh examples          # builds build/hello_xcp
# or: cmake -B build -S . -DXCPLITE_BUILD_EXAMPLES=ON && cmake --build build --target hello_xcp
```

### Step B — Start the server (background terminal)

```bash
cd /home/lunarmist/Documents/elyndra/XCPlite
./build/hello_xcp
```

Confirm it prints XCP-server startup and listens on UDP 5555. The bundled
`CANape/CANape.ini` is pre-configured for XCP on UDP 5555 if you prefer
CANape as the master tool.

### Step C — Connect Member 3

```bash
cd /home/lunarmist/Documents/elyndra
can_env/bin/python demo.py --run-xcp --host localhost --port 5555
```

This connects, discovers characteristics from the A2L, reads
`params.counter_max` (read-only), and reports whether the ECU supports
calibration. **No write happens yet.**

### Step D — Hot-calibration write (DANGER — requires authorization)

```bash
can_env/bin/python demo.py --run-xcp --host localhost --port 5555 --authorize
```

Write to `params.counter_max` is attempted **only** when all four gates
hold:
1. ECU connected
2. ECU reports `supports_calibration == True` (never assumed)
3. `--authorize` passed (Member 4 authorization)
4. Target is a discovered A2L characteristic within declared min/max

Every write is verified by readback; mismatch → rollback. If the ECU does
not report calibration support, the write path is blocked with a clear
error.

> **Scope boundary (Member 3):** Do not assume every ECU supports hot
> calibration. If the selected ECU does not support online calibration,
> document the limitation and demonstrate using the development ECU /
> simulator (`hello_xcp`). Do not perform arbitrary live memory writes.

## 3. Observe CAN bus read-only (EcuBus-Pro source)

EcuBus-Pro on Linux exposes the `simulate` and `slcan` CAN vendors. It can
log traffic to a SocketCAN interface (e.g. `vcan0`). Member 3 can observe
that bus read-only — **no calibration writes through SocketCAN.**

### Step A — Bring up the SocketCAN interface

```bash
sudo ip link add vcan0 type vcan
sudo ip link set vcan0 up
ip link show vcan0
```

### Step B — Start EcuBus-Pro

- Launch EcuBus-Pro (Electron), select the `simulate` vendor on `vcan0`,
- Begin logging / replaying CAN traffic.

### Step C — Observe with Member 3

```bash
cd /home/lunarmist/Documents/elyndra
can_env/bin/python demo.py --observe-can --can-channel vcan0
```

Reads up to 10 frames and stops (Ctrl-C to stop earlier). Calibration
support is `False` on this transport — use the XCP client (Step 2) for
writes.

## 4. One-command run script

```bash
cd /home/lunarmist/Documents/elyndra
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

## 5. Member 3 ↔ other members (handoffs)

| From | To | What Member 3 provides |
|---|---|---|
| Member 2 | Member 3 | Fault category, supporting signals, confidence, `is_calibration_plausible` |
| Member 3 | Member 4 | Candidate calibration package, ECU compatibility, intended effect, validation evidence |
| Member 4 | Member 3 | Authorization decision, constraint violations, required recovery conditions |

Member 3 consumes Member 2's diagnosis dict (`recommend.engine.recommend(diagnosis)`)
and emits a `calibration.Package` for Member 4 to approve/reject.

## 6. Safety & standards

- ASAM XCP command IDs + error codes (`constants.py`)
- ASAM A2L characteristic parsing (`xcp.py discover()`)
- ISO 14229 UDS service IDs referenced (`constants.py`)
- ISO 26262 ASIL classes per change, rate-of-change (`max_delta`) limits
- Mandatory baseline snapshot before any change; rollback target immutable
- Write-verify on every calibration write; mismatch triggers rollback
- Seed/Key (XCP UNLOCK / UDS 0x27) modeled; ECU algorithm supplied by
  integrator — never guessed
- No arbitrary live memory writes: only discovered A2L characteristics
  within declared min/max

## 7. Files

```
calibration.py    Change + Package data model; JSON audit; status lifecycle
recommend.py      Engine: fault -> bounded calibration candidates
simulate.py       Simulator: signal coupling, rate limits, side-effects
transport.py      Transport ABC; VirtualTransport; PyxcpTransport; SocketCanTransport; CRC-16
xcp.py            XcpClient (connect/unlock/upload/download/cal-page/DAQ,
                  write-verify); RecoveryManager (snapshot/rollback)
demo.py           Self-check + optional live XCP / CAN observation
run.sh            One-command build + run
MEMBER3_RUN.md    This file
```
