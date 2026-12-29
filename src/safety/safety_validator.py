"""Configurable safety validation for ECU calibration proposals."""

from datetime import datetime, timezone
from math import isfinite
from numbers import Real
from typing import Any, Mapping


class SafetyValidator:
    """Validate calibration proposals against configured safety constraints."""

    def __init__(
        self,
        parameter_limits: Mapping[str, tuple[float, float]],
        max_step_sizes: Mapping[str, float],
    ) -> None:
        if not parameter_limits:
            raise ValueError("Parameter limits cannot be empty.")

        self.parameter_limits = dict(parameter_limits)
        self.max_step_sizes = dict(max_step_sizes)

        for name, limits in self.parameter_limits.items():
            if (
                not isinstance(name, str)
                or not name
                or not isinstance(limits, (tuple, list))
                or len(limits) != 2
            ):
                raise ValueError("Each parameter needs a valid (minimum, maximum) pair.")

            minimum, maximum = limits
            if (
                not self._is_number(minimum)
                or not self._is_number(maximum)
                or minimum >= maximum
            ):
                raise ValueError(f"Invalid safety limits for {name}.")

        for name, step in self.max_step_sizes.items():
            if not isinstance(name, str) or not name:
                raise ValueError("Invalid parameter name in step-size limits.")
            if not self._is_number(step) or step <= 0:
                raise ValueError(f"Invalid maximum step size for {name}.")

    @staticmethod
    def _is_number(value: Any) -> bool:
        return (
            isinstance(value, Real)
            and not isinstance(value, bool)
            and isfinite(float(value))
        )

    def validate(
        self,
        proposal: Mapping[str, Any],
        vehicle_info: Mapping[str, Any],
        authorized: bool,
    ) -> dict[str, Any]:
        """Return an APPROVED or REJECTED decision with validation details."""

        reasons = []
        checks = {}

        def record(name: str, passed: bool, reason: str) -> None:
            checks[name] = {
                "passed": passed,
                "reason": reason,
            }
            if not passed:
                reasons.append(reason)

        if not isinstance(proposal, Mapping):
            proposal = {}

        if not isinstance(vehicle_info, Mapping):
            vehicle_info = {}

        current = proposal.get("current_values")
        proposed = proposal.get("proposed_values")

        valid_current = isinstance(current, Mapping) and bool(current)
        valid_proposed = isinstance(proposed, Mapping) and bool(proposed)

        record(
            "proposal_structure",
            valid_current and valid_proposed,
            "Current and proposed parameter values must be non-empty mappings."
            if not (valid_current and valid_proposed)
            else "Proposal structure is valid.",
        )

        vehicle_id = vehicle_info.get("vehicle_id")
        compatible = proposal.get("compatible_vehicles")

        compatibility_ok = (
            isinstance(vehicle_id, str)
            and bool(vehicle_id.strip())
            and isinstance(compatible, (list, tuple, set))
            and vehicle_id in compatible
        )

        record(
            "vehicle_compatibility",
            compatibility_ok,
            "Vehicle is missing or is not listed as compatible."
            if not compatibility_ok
            else "Vehicle compatibility confirmed.",
        )

        record(
            "authorization",
            authorized is True,
            "Calibration authorization is missing or invalid."
            if authorized is not True
            else "Calibration authorization confirmed.",
        )

        values_valid = valid_current and valid_proposed
        if values_valid:
            values_valid = set(current) == set(proposed)

        record(
            "parameter_consistency",
            values_valid,
            "Current and proposed parameter names must match exactly."
            if not values_valid
            else "Current and proposed parameters match.",
        )

        if values_valid:
            for name in current:
                if name not in self.parameter_limits:
                    record(
                        f"{name}_configured",
                        False,
                        f"No safety limits configured for parameter '{name}'.",
                    )
                    continue

                old = current[name]
                new = proposed[name]

                numeric = self._is_number(old) and self._is_number(new)
                record(
                    f"{name}_numeric",
                    numeric,
                    f"Parameter '{name}' contains an invalid numeric value."
                    if not numeric
                    else f"Parameter '{name}' values are numeric.",
                )

                if not numeric:
                    continue

                minimum, maximum = self.parameter_limits[name]
                within_limits = minimum <= float(new) <= maximum

                record(
                    f"{name}_range",
                    within_limits,
                    f"Proposed '{name}' is outside configured safety limits."
                    if not within_limits
                    else f"Proposed '{name}' is within configured limits.",
                )

                step_limit = self.max_step_sizes.get(name)
                step_ok = (
                    step_limit is not None
                    and abs(float(new) - float(old)) <= step_limit
                )

                record(
                    f"{name}_step",
                    step_ok,
                    f"Change to '{name}' exceeds its configured step limit "
                    "or has no step limit configured."
                    if not step_ok
                    else f"Change to '{name}' is within its step limit.",
                )

        approved = not reasons

        return {
            "decision": "APPROVED" if approved else "REJECTED",
            "reasons": reasons,
            "checks": checks,
            "audit": {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "vehicle_id": vehicle_id,
                "authorized": authorized is True,
            },
        }
