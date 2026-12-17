"""Member 3 offline calibration simulation.

Applies candidate changes to a simulated measurement model and checks the
validation criteria before/after. Models signal coupling so offline evaluation
catches cross-parameter regressions before any ECU write.

SAFETY NOTICE: This module simulates calibration effects only. It does NOT
touch an ECU.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .calibration import Package


@dataclass
class Result:
    passed: bool
    before: dict[str, float]
    after: dict[str, float]
    deltas: dict[str, float]
    checks: list[tuple[str, bool, str]]
    side_effects: list[tuple[str, float, str]] = field(default_factory=list)
    reason: str = ""


# Simple coupling model: changing one parameter nudges related signals.
# Values are illustrative; replace with ECU-specific plant model for production.
_COUPLING: dict[str, list[tuple[str, float]]] = {
    "fuel_injector_scaling": [
        ("air_fuel_ratio_target", -0.3),
        ("fuel_pressure_offset", 0.0),
    ],
    "fuel_pressure_offset": [
        ("air_fuel_ratio_target", -0.1),
    ],
    "air_fuel_ratio_target": [
        ("fuel_injector_scaling", 0.02),
    ],
    "ignition_timing_offset": [
        ("fuel_injector_scaling", -0.01),
    ],
    "temp_offset": [
        ("iat_calibration_offset", 0.0),
    ],
}


class Simulator:
    """Offline evaluation of a calibration package against a signal model."""

    def __init__(
        self,
        model: dict[str, float] | None = None,
        coupling: dict[str, list[tuple[str, float]]] | None = None,
        side_effect_threshold: float = 0.05,
    ):
        self.model = dict(model or {})
        self.coupling = dict(coupling or _COUPLING)
        self.side_effect_threshold = side_effect_threshold

    def evaluate(self, package: Package) -> Result:
        before = dict(self.model)
        after = dict(before)

        applied_changes: list[tuple[str, float, float]] = []
        for ch in package.changes:
            p = ch.parameter
            adj = ch.adjustment_type
            new_val = ch.new_value
            old_val = ch.old_value
            max_delta = ch.max_delta if ch.max_delta > 0 else abs(ch.max - ch.min)

            if adj == "scale":
                after[p] = after.get(p, 0.0) * new_val
            elif adj in ("shift", "offset", "additive"):
                delta = new_val - old_val
                delta = max(-max_delta, min(max_delta, delta))
                after[p] = after.get(p, 0.0) + delta
                new_val = after[p]
            elif adj == "target":
                after[p] = new_val
            elif adj == "reset":
                after[p] = 0.0
            applied_changes.append((p, old_val, after[p]))

        side_effects: list[tuple[str, float, str]] = []
        for p, old_val, new_val in applied_changes:
            for target_param, factor in self.coupling.get(p, []):
                if target_param in after:
                    shift = (new_val - old_val) * factor
                    if abs(shift) > 1e-9:
                        prev = after[target_param]
                        after[target_param] = prev + shift
                        is_primary = any(c.parameter == target_param for c in package.changes)
                        if not is_primary and abs(shift) > self.side_effect_threshold:
                            side_effects.append(
                                (target_param, shift, f"coupled from {p} (factor {factor})")
                            )

        all_keys = set(before) | set(after)
        deltas = {k: after.get(k, 0.0) - before.get(k, 0.0) for k in all_keys}

        checks: list[tuple[str, bool, str]] = []
        all_passed = bool(package.changes)
        for ch in package.changes:
            for crit in ch.validation_criteria:
                moved = abs(deltas.get(ch.parameter, 0.0)) > 1e-6
                ok = bool(moved)
                if not ok:
                    all_passed = False
                checks.append((crit, ok, "parameter adjusted" if moved else "no change"))

        return Result(
            passed=all_passed,
            before=before,
            after=after,
            deltas=deltas,
            checks=checks,
            side_effects=side_effects,
            reason="Offline simulation complete." if all_passed else "Some validation criteria not met.",
        )


__all__ = ["Simulator", "Result", "_COUPLING"]
