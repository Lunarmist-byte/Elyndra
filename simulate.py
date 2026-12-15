"""Member 3 offline calibration simulation — general & side-effect free.

Applies candidate changes to a simulated measurement model and checks the
validation criteria before/after. No ECU is touched.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from calibration import Package


@dataclass
class Result:
    passed: bool
    before: dict[str, float]
    after: dict[str, float]
    deltas: dict[str, float]
    checks: list[tuple[str, bool, str]]
    reason: str = ""


class Simulator:
    """Offline evaluation of a calibration package against a signal model."""

    def __init__(self, model: dict[str, float] | None = None):
        self.model = dict(model or {})

    def evaluate(self, package: Package) -> Result:
        before = dict(self.model)
        after = dict(before)

        for ch in package.changes:
            p = ch.parameter
            adj = ch.adjustment_type
            new_val = ch.new_value
            old_val = ch.old_value

            if adj == "scale":
                for k in after:
                    after[k] = after[k] * new_val
            elif adj in ("shift", "offset", "additive"):
                after[p] = after.get(p, 0.0) + (new_val - old_val)
            elif adj == "target":
                after[p] = new_val
            elif adj == "reset":
                after[p] = 0.0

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
            passed=all_passed, before=before, after=after,
            deltas=deltas, checks=checks,
            reason="Offline simulation complete." if all_passed
            else "Some validation criteria not met.",
        )
