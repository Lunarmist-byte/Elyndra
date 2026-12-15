#!/usr/bin/env python3
"""Member 3 self-check — standards-accurate, offline-safe by default.

SAFETY NOTICE: this demo performs NO live ECU write unless you explicitly
pass --authorize AND the connected ECU reports calibration support.

Wiring:
  A2L discovery -> recommendation -> package -> offline simulation
  (with side-effects) -> write-verify rollback -> XCP transport readiness

Live targets (optional flags):
  --run-xcp      : connect to XCPlite hello_xcp (XCP-on-Ethernet, UDP 5555)
  --observe-can  : observe CAN bus read-only via SocketCAN (EcuBus-Pro source)
  --authorize    : enable the Member 3 calibration write path (DANGER)
"""

from __future__ import annotations

import argparse
import json
import struct

from calibration import Package, new_version, now_iso
from recommend import Engine
from simulate import Simulator
from transport import VirtualTransport, PyxcpTransport, SocketCanTransport
from xcp import (
    XcpClient,
    RecoveryManager,
    connect_virtual_xcp_ecu,
    observe_can_bus,
)


def struct_pack_U16(value: int) -> bytes:
    return struct.pack(">H", value & 0xFFFF)


def run_offline_flow() -> None:
    """Fully offline self-check using a virtual transport."""
    eng = Engine()

    diagnoses = [
        {"fault_category": "engine_overheat", "confidence": 0.88,
         "is_calibration_plausible": True,
         "supporting_signals": {"0x05": 125.0, "0x01": 82.0}},
        {"fault_category": "lean_condition", "confidence": 0.81,
         "is_calibration_plausible": True,
         "supporting_signals": {"0x0A": 12.0, "0x01": 70.0}},
        {"fault_category": "temperature_sensor_failure", "confidence": 0.95,
         "is_calibration_plausible": False, "supporting_signals": {"0x05": -40.0}},
    ]

    print("=== Calibration recommendations ===")
    current_values = {
        "fuel_injector_scaling": 1.0, "fuel_pressure_offset": 0.0,
        "air_fuel_ratio_target": 14.7, "temp_offset": 0.0,
    }
    for d in diagnoses:
        rec = eng.recommend(d, current_values=current_values)
        print(f"\nFault: {d['fault_category']} (conf {d['confidence']})")
        if rec.rejected:
            print(f"  REJECTED: {rec.reject_reason}")
            continue
        for c in rec.candidates:
            print(f"  {c.parameter} ({c.adjustment_type}): "
                  f"{c.old_value} -> {c.new_value} {c.unit} "
                  f"[{c.min}, {c.max}] ASIL={c.asil}")
            print(f"    safety_ok={c.safety_ok} {c.reason}")

    # Package + offline simulation (Member 3 deliverable).
    rec = eng.recommend(diagnoses[1], current_values=current_values)
    pkg = Package(
        version=new_version(), timestamp=now_iso(),
        ecu_id="bench-ecu-01", fault_category=rec.fault_category,
        baseline_snapshot=dict(current_values),
    )
    for c in rec.candidates:
        if c.safety_ok:
            pkg.changes.append(c.to_change())

    sim = Simulator(dict(current_values))
    res = sim.evaluate(pkg)
    pkg.validation_result = {
        "passed": res.passed,
        "deltas": res.deltas,
        "side_effects": res.side_effects,
    }
    # Member 4 authorization step (simulated): approve before apply.
    pkg.approve(
        authorized_by="Member-4-safety-gate",
        checks=["bounds-within-A2L-limits", "max_delta-respected",
                "no-unauthorized-write"],
        asil="ASIL_C",
    )
    pkg.mark_applied()

    print("\n=== Package + offline simulation ===")
    print(f"status={pkg.status} passed={res.passed}")
    print(f"deltas={res.deltas}")
    if res.side_effects:
        print("side-effects (review with Member 4 safety gate):")
        for p, delta, note in res.side_effects:
            print(f"  {p}: {delta:+.4f} ({note})")
    for crit, ok, note in res.checks:
        print(f"  {crit}: {'PASS' if ok else 'FAIL'} ({note})")

    # Recovery: write-verify-rollback on a virtual transport that reports
    # calibration support (offline simulation of an ECU that supports it).
    print("\n=== Recovery (write-verify rollback on virtual ECU) ===")
    vt = VirtualTransport(
        supports_calibration=True,
        memory={0x80010004: struct_pack_U16(1000),
                0x80010000: struct_pack_U32(10000),
                0x80010008: struct_pack_F32(1.0)},
    )
    client = XcpClient(transport=vt,
                       a2l_path="XCPlite/hello_xcp_V2.3.a2l")
    client.connect()
    client.discover()
    mgr = RecoveryManager(xcp=client)
    mgr.snapshot(pkg, current_values)
    rres = mgr.rollback(pkg, authorized=True)
    print(f"{rres.detail} (ok={rres.ok})")
    print(f"package status: {pkg.status}")
    client.disconnect()


def struct_pack_U32(value: int) -> bytes:
    return struct.pack(">I", value & 0xFFFFFFFF)


def struct_pack_F32(value: float) -> bytes:
    return struct.pack(">f", value)


def run_live_xcp_flow(host: str, port: int, authorize: bool) -> None:
    """Connect to XCPlite hello_xcp and demonstrate discovery + guarded write."""
    print(f"\n=== Live XCP flow: {host}:{port} (authorize={authorize}) ===")
    try:
        client = connect_virtual_xcp_ecu(host=host, port=port)
    except (RuntimeError, TimeoutError) as exc:
        print(f"XCP connect failed (safe fallback): {exc}")
        print("Tip: build and start XCPlite hello_xcp first "
              "(see MEMBER3_RUN.md).")
        return

    info = client.info
    print(f"connected={info.connected}")
    print(f"supports_calibration={info.supports_calibration}")
    print(f"server_id={info.server_id}")
    print(f"calibration_page={info.calibration_page}")

    chars = client.characteristics()
    print(f"discovered characteristics: {list(chars.keys())}")

    # Read ALL discovered characteristics — show actual ECU values.
    print("\n--- Live ECU calibration values (read-only) ---")
    for name in sorted(chars.keys()):
        try:
            val = client.read(name)
            ch = chars[name]
            print(f"  {name}: {val} [{ch.datatype}] "
                  f"bounds=[{ch.min}, {ch.max}] unit={ch.unit}")
        except TimeoutError as exc:
            ch = chars[name]
            print(f"  {name}: READ TIMEOUT ({exc}) "
                  f"[{ch.datatype}] bounds=[{ch.min}, {ch.max}]")

    # Guarded write — ONLY if authorized AND ECU supports calibration.
    if authorize and info.supports_calibration and "params.counter_max" in chars:
        print("\n--- Hot calibration write (guarded) ---")
        print("Authorization granted and ECU supports calibration — "
              "attempting write-verify on params.counter_max ...")
        try:
            ok = client.write("params.counter_max", 2000, authorized=True)
            print(f"write params.counter_max=2000 -> {'OK' if ok else 'FAILED'}")
            if ok:
                rb = client.read("params.counter_max")
                print(f"readback params.counter_max = {rb} "
                      f"(match={abs(rb - 2000) < 1e-6 if rb is not None else False})")
        except (RuntimeError, TimeoutError) as exc:
            print(f"Write blocked by safety gate or timed out: {exc}")
    else:
        print(f"\n--- Hot calibration write: not attempted ---")
        print(f"  authorize={authorize}")
        print(f"  supports_calibration={info.supports_calibration}")
        print("  Write path requires: connected + ECU calibration support "
              "+ --authorize + A2L bounds check + readback verify.")

    # Optional: DAQ measurement snapshot
    print("\n--- DAQ measurement snapshot ---")
    try:
        if client.start_daq(0):
            import time as _time
            _time.sleep(0.3)
            daq_vals = client.read_daq(0)
            print(f"  DAQ values: {daq_vals}")
            client.stop_daq(0)
        else:
            print("  DAQ start not supported by this transport/ECU.")
    except Exception as exc:
        print(f"  DAQ read skipped: {exc}")

    try:
        client.disconnect()
    except Exception as exc:
        print(f"Disconnect warning (safe fallback): {exc}")


def run_can_observe_flow(channel: str) -> None:
    """Observe a CAN bus read-only (e.g. traffic from EcuBus-Pro simulate)."""
    print(f"\n=== CAN observation (read-only): {channel} ===")
    try:
        transport = observe_can_bus(channel=channel)
    except RuntimeError as exc:
        print(f"CAN open failed (safe fallback): {exc}")
        print("Tip: bring up the SocketCAN interface and start EcuBus-Pro "
              "simulate vendor on it (see MEMBER3_RUN.md).")
        return

    print(f"connected={transport.is_connected()}")
    print("supports_calibration=False (read-only SocketCAN transport)")
    print("Reading frames (Ctrl-C to stop)...")

    try:
        import can  # type: ignore
        bus = getattr(transport, "_bus", None)
        if bus is None:
            print("No underlying CAN bus available.")
            transport.disconnect()
            return
        count = 0
        for msg in bus:
            count += 1
            print(f"  frame id=0x{msg.arbitration_id:03X} "
                  f"dlc={msg.dlc} data={msg.data.hex(' ')}")
            if count >= 10:
                break
    except KeyboardInterrupt:
        pass
    finally:
        transport.disconnect()
    print("CAN observation stopped.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Member 3 ECU calibration demo (offline-safe by default).")
    parser.add_argument("--run-xcp", action="store_true",
                        help="connect to XCPlite hello_xcp XCP server")
    parser.add_argument("--host", default="localhost",
                        help="XCP server host (default: localhost)")
    parser.add_argument("--port", type=int, default=5555,
                        help="XCP server port (default: 5555)")
    parser.add_argument("--observe-can", action="store_true",
                        help="observe CAN bus read-only via SocketCAN")
    parser.add_argument("--can-channel", default="vcan0",
                        help="SocketCAN channel (default: vcan0)")
    parser.add_argument("--authorize", action="store_true",
                        help="DANGER: enable Member 3 calibration write path")

    args = parser.parse_args()

    run_offline_flow()

    if args.run_xcp:
        run_live_xcp_flow(args.host, args.port, args.authorize)

    if args.observe_can:
        run_can_observe_flow(args.can_channel)

    print("\n=== Member 3 demo complete ===")


if __name__ == "__main__":
    main()
