## 1. Dual-Track Tech Stack Architecture

| Architectural Layer | Track A: Fast Working MVP (100% Python / Virtual) | Track B: Low-Latency Upgrade (C++ / Real-Time) | Seamless Upgrade Path |
| :--- | :--- | :--- | :--- |
| **1. OS & Scheduling** | Standard Ubuntu Linux (or WSL2 / VM) | Linux Kernel with `PREEMPT_RT` (`isolcpus`, `SCHED_FIFO`) | Same Linux user-space binaries; switches kernel scheduling to deterministic microsecond latency. |
| **2. CAN Bus Transport** | SocketCAN (`vcan0` virtual CAN) | SocketCAN (`can0` via `gs_usb` / `peak_usb`) + `SO_TIMESTAMPING` | Identical socket API (`AF_CAN`); change interface name from `"vcan0"` to `"can0"`. |
| **3. Virtual ECU & Fault Sim** | **EcuBus-Pro** + **Vector XCPlite** | Hardware ECU / HIL Bench + **Vector XCPlite** (Lock-free C11/C++17) | XCPlite runs natively in C/C++; point XCP master from loopback to physical Ethernet/CAN. |
| **4. Acquisition & DBC Decode** | `python-can` + `cantools` (Pure Python) | `dbcppp` (C++17 DBC engine) + C++ SocketCAN reader | Replace Python decoding loop with `dbcppp` bindings or C++ reader to eliminate GIL overhead. |
| **5. Diagnostics & Calibration** | `udsoncan` + `pyXCP` (Pure Python mode) | `pyXCP` (compiled with C++ `daq_stim` & `cpp_ext`) | Recompile `pyXCP` with C++ extensions to offload high-frequency DAQ packet parsing. |
| **6. ML Inference & Uncertainty** | `scikit-learn` + `MAPIE` (Conformal Prediction) | **ONNX Runtime** (C++ / Python) + `MAPIE` | Export trained `scikit-learn` model to `.onnx` for sub-millisecond inference with identical outputs. |
| **7. Safety Gate & Rollback** | Python (`pydantic` rules + JSON baseline snapshot) | Compiled C++ / Rust State Machine + POSIX Shared Memory | Move A2L bounds checker and atomic XCP rollback trigger into a dedicated C++ process on an isolated CPU core. |
| **8. Telemetry & Benchmarking** | `time.perf_counter_ns()` + CSV / `.blf` logs | `CLOCK_MONOTONIC` + `cyclictest` + **Eclipse Iceoryx** (Zero-copy IPC) | Replace Python timers and queues with hardware timestamps and lock-free shared memory ring buffers. |

---

## 2. Project Milestone Mapping (12 Deliverables)

1. **Live Data Acquisition:** Capture live CAN/CAN-FD frames over SocketCAN (`vcan0` in Track A, `can0` in Track B) and decode signals against `.dbc` definitions via `cantools` / `dbcppp`.
2. **Reliable Processing:** Attach hardware/kernel receive timestamps (`SO_TIMESTAMPING`), measure pipeline latency (`t_out - t_rx`), and validate DLC, CRC, rolling counters, and signal physical ranges.
3. **Fault Detection:** Inject abnormal conditions (sensor drift, stuck values, message dropouts) via **EcuBus-Pro** scripts and detect anomalies using sliding-window statistical and ML detectors.
4. **Fault Diagnosis:** Classify supported faults using `scikit-learn` / **ONNX Runtime** and extract feature attributions/signal evidence for root-cause reporting.
5. **Diagnostic Uncertainty:** Wrap classifiers with **MAPIE** (Conformal Prediction) to produce calibrated confidence intervals and abstain when predictions fall below confidence thresholds.
6. **Generalization:** Record separate drive-cycle logs (`.blf` / `.asc`) across varying loads and operating conditions, holding out complete trips during model training and validation.
7. **Calibration Decision:** Separate physical hardware faults (e.g., open-circuit sensor voltages requiring repair) from calibration drift (e.g., trim offsets or threshold miscalibration).
8. **Calibration Recommendation:** Compute bounded candidate parameter updates (e.g., fuel trim or target offset) mapped to valid A2L characteristic addresses.
9. **Safety Validation:** Enforce deterministic pre-write checks (`pydantic` in Track A, C++ state machine in Track B) to reject proposals violating A2L min/max limits, step-size deltas, or UDS Security Access (`0x27`).
10. **Hot Calibration Demonstration:** Connect `pyXCP` to **Vector XCPlite** (or compatible test ECU) to execute online RAM parameter updates (`XCP DOWNLOAD`) without rebooting the ECU.
11. **Recovery:** Maintain an atomic baseline snapshot of calibration segments; automatically revert via `XCP DOWNLOAD` if post-calibration DAQ telemetry breaches safety thresholds or fails verification.
12. **End-to-End Integration:** Orchestrate the closed loop from live SocketCAN capture through ML diagnosis, safety gating, hot XCP calibration, and automated rollback verification.

---

## 3. Recommended Execution Roadmap

### Phase 1: Build & Verify Functionality (Track A)
* Bring up Linux `vcan0` and simulate multi-node CAN + UDS traffic in **EcuBus-Pro**.
* Compile **Vector XCPlite** locally as a virtual XCP-enabled ECU exposing tunable RAM parameters and an `.a2l` file.
* Implement the end-to-end Python pipeline (`python-can` -> `cantools` -> `scikit-learn`/`MAPIE` -> `pydantic` Safety Gate -> `pyXCP`/`udsoncan`).
* Validate all 12 milestones and log baseline latency metrics using `time.perf_counter_ns()`.

### Phase 2: Profile & Eliminate Latency Bottlenecks (Track B)
* Identify hot spots from Phase 1 latency logs.
* Swap `cantools` for `dbcppp` (C++17 DBC parser) and export the ML classifier to **ONNX Runtime**.
* Compile `pyXCP` C++ extensions (`daq_stim`) for non-blocking DAQ acquisition.
* Deploy on a Linux kernel with `PREEMPT_RT`, isolate the real-time acquisition and safety gate process onto dedicated CPU cores (`isolcpus`, `SCHED_FIFO`), and switch from `vcan0` to a physical `gs_usb` or PEAK CAN interface.
