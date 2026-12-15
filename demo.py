#!/usr/bin/env python3
"""Member 3 self-check — fully offline, no hardware or libraries required.

Wiring: recommendation -> package -> simulation -> recovery -> XCP readiness
(virtual transport; pyxcp transport exercised if available).
"""

from __future__ import annotations

import json

from calibration import Package, new_version, now_iso
from recommend import Engine
from simulate import Simulator
from transport import VirtualTransport, PyxcpTransport
from xcp import XcpClient, RecoveryManager


def main() -> None:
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
    for d in diagnoses:
        rec = eng.recommend(d)
        print(f"\nFault: {d['fault_category']} (conf {d['confidence']})")
        if rec.rejected:
            print(f"  REJECTED: {rec.reject_reason}")
            continue
        for c in rec.candidates:
            print(f"  {c.parameter} ({c.adjustment_type}): "
                  f"{c.old_value} -> {c.new_value} {c.unit}")
            print(f"    safety_ok={c.safety_ok} {c.reason}")

    # Package + offline simulation
    rec = eng.recommend(diagnoses[1])
    pkg = Package(
        version=new_version(), timestamp=now_iso(),
        ecu_id="bench-ecu-01", fault_category=rec.fault_category,
        baseline_snapshot={"fuel_injector_scaling": 1.0, "fuel_pressure_offset": 0.0},
    )
    for c in rec.candidates:
        if c.safety_ok:
            pkg.changes.append(c.to_change())

    sim = Simulator({"fuel_injector_scaling": 1.0, "fuel_pressure_offset": 0.0})
    res = sim.evaluate(pkg)
    pkg.validation_result = {"passed": res.passed, "deltas": res.deltas}
    pkg.mark_applied()

    print("\n=== Package + offline simulation ===")
    print(f"status={pkg.status} passed={res.passed}")
    print(f"deltas={res.deltas}")
    for crit, ok, note in res.checks:
        print(f"  {crit}: {'PASS' if ok else 'FAIL'} ({note})")

    # Recovery with virtual transport (offline; no real ECU)
    mgr = RecoveryManager()
    mgr.snapshot(pkg, {"fuel_injector_scaling": 1.0})
    rres = mgr.rollback(pkg, authorized=False)
    print(f"\n=== Recovery ===\n{rres.detail} (ok={rres.ok})")
    print(f"package status: {pkg.status}")

    # XCP readiness: virtual transport (offline-safe default)
    client = XcpClient()
    client.connect()
    print("\n=== XCP readiness (virtual transport) ===")
    print(f"connected={client.info.connected}")
    print(f"supports_calibration={client.info.supports_calibration}")
    print("live write: gated on ECU support + authorization (not attempted)")

    # XCP readiness: pyxcp transport degrades gracefully if unavailable
    print("\n=== XCP readiness (pyxcp transport) ===")
    pt = PyxcpTransport(channel="vcan0", interface="can")
    client_pt = XcpClient(transport=pt)
    info = client_pt.connect()
    print(f"connected={info.connected} error={info.error}")
    print(f"supports_calibration={info.supports_calibration}")
    client_pt.disconnect()

    # A2L discovery from vendored XCPlite sample (read-only)
    client2 = XcpClient(a2l_path="XCPlite/hello_xcp_V2.3.a2l")
    chars = client2.discover()
    print("\n=== A2L discovery ===")
    print(f"characteristics={[c.name for c in chars]}")
    for c in chars:
        print(f"  {c.name}: addr=0x{c.address:X} dtype={c.datatype} "
              f"[{c.min}, {c.max}] unit={c.unit}")


if __name__ == "__main__":
    main()
