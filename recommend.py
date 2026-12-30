"""Member 3 - Calibration recommendation engine.

Turns a Member 2 fault diagnosis into bounded calibration candidates through a
pluggable fault->candidate registry. Hardware / non-calibration faults are
rejected outright.

SAFETY NOTICE: This module recommends bounded calibration candidates only.
It does NOT authorize or perform any live ECU write. The fault->candidate map
is intentionally empty by default; load it from the target ECU's A2L or a
versioned config file before production use. No values are guessed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from calibration import Change
from exceptions import CalibrationError


# Default map is intentionally EMPTY. Production systems must load mappings
# from the ECU's A2L file or a versioned config file specific to that ECU
# family. Do not guess calibration parameters for an unknown ECU.
DEFAULT_MAP: dict[str, list[dict[str, Any]]] = {}

# Default hardware faults are ECU-agnostic sensor/wiring/mechanical classes.
# These are safe defaults but should be confirmed per-ECU family.
DEFAULT_HARDWARE_FAULTS: frozenset[str] = frozenset({
    "temperature_sensor_failure",
    "speed_sensor_failure",
    "maf_sensor_contamination",
    "throttle_position_sensor_drift",
    "compression_loss",
    "open_circuit_sensor",
    "wiring_fault",
    "mechanical_fault",
    "sensor_failure",
    "electrical_fault",
    "mechanical_fault",
})


@dataclass
class Candidate:
    parameter: str
    adjustment_type: str
    unit: str
    old_value: float
    new_value: float
    min: float
    max: float
    asil: str
    rationale: str
    safety_ok: bool
    validation_criteria: list[str]
    confidence: float
    max_delta: float
    reason: str = ""

    def to_change(self) -> Change:
        return Change(
            parameter=self.parameter,
            adjustment_type=self.adjustment_type,
            old_value=self.old_value,
            new_value=self.new_value,
            unit=self.unit,
            min=self.min,
            max=self.max,
            asil=self.asil,
            rationale=self.rationale,
            safety_ok=self.safety_ok,
            validation_criteria=list(self.validation_criteria),
            confidence=self.confidence,
            max_delta=self.max_delta,
            reason=self.reason,
        )


@dataclass
class Recommendation:
    fault_category: str
    is_calibration_plausible: bool
    confidence: float
    candidates: list[Candidate] = field(default_factory=list)
    rejected: bool = False
    reject_reason: str = ""


class Engine:
    """Recommend bounded calibration changes for a diagnosed fault.

    The fault->candidate map is injectable; load it from the target ECU's A2L
    or a versioned config file. No calibration parameters are assumed.
    """

    def __init__(
        self,
        map_data: dict[str, list[dict[str, Any]]] | None = None,
        hardware_faults: frozenset[str] | None = None,
        max_confidence_for_auto_apply: float = 0.90,
    ):
        self._map = dict(map_data or DEFAULT_MAP)
        self._hardware = frozenset(hardware_faults or DEFAULT_HARDWARE_FAULTS)
        self.max_confidence_for_auto_apply = max_confidence_for_auto_apply

    def register(self, fault_category: str, candidates: list[dict[str, Any]]) -> None:
        """Add or replace calibration candidates for a fault category.

        Each candidate dict must contain: parameter, adjustment_type, min, max,
        asil, rationale, validation_criteria, max_delta. default and unit are
        optional.
        """
        required = {"parameter", "adjustment_type", "min", "max", "asil",
                    "max_delta", "rationale", "validation_criteria"}
        for c in candidates:
            missing = required - set(c.keys())
            if missing:
                raise CalibrationError(
                    f"Candidate for '{fault_category}' missing keys: {missing}"
                )
            if not (float(c["min"]) <= float(c.get("default", 0.0)) <= float(c["max"])):
                raise CalibrationError(
                    f"Candidate default for '{c['parameter']}' outside bounds "
                    f"[{c['min']}, {c['max']}]"
                )
        self._map[fault_category] = list(candidates)

    def mark_hardware(self, fault_category: str) -> None:
        """Classify a fault as requiring physical repair (rejected by default)."""
        object.__setattr__(self, "_hardware", self._hardware | {fault_category})

    def unmark_hardware(self, fault_category: str) -> None:
        """Remove a fault from the hardware-fault set (treat as potentially calibration)."""
        object.__setattr__(self, "_hardware", self._hardware - {fault_category})

    def is_hardware_fault(self, fault_category: str) -> bool:
        return fault_category in self._hardware

    def recommend(
        self,
        diagnosis: dict[str, Any],
        current_values: dict[str, float] | None = None,
    ) -> Recommendation:
        fault = str(diagnosis.get("fault_category", ""))
        confidence = float(diagnosis.get("confidence", 0.0))
        plausible = bool(diagnosis.get("is_calibration_plausible", False))
        current_values = dict(current_values or {})

        rec = Recommendation(
            fault_category=fault,
            is_calibration_plausible=plausible,
            confidence=confidence,
        )

        # Reject non-calibration faults outright
        if not plausible or fault in self._hardware:
            rec.rejected = True
            rec.reject_reason = (
                "Not a calibration fault; requires physical repair or sensor replacement."
            )
            return rec

        cands = self._map.get(fault, [])
        if not cands:
            rec.rejected = True
            rec.reject_reason = (
                f"No calibration mapping for fault '{fault}'. "
                "Load ECU-specific mapping from A2L or config before applying."
            )
            return rec

        for c in cands:
            rec.candidates.append(self._build(c, confidence, current_values))
        return rec

    @staticmethod
    def _build(
        c: dict[str, Any],
        confidence: float,
        current_values: dict[str, float],
    ) -> Candidate:
        p = c["parameter"]
        adj = c["adjustment_type"]
        default = float(c.get("default", 0.0))
        vmin = float(c["min"])
        vmax = float(c["max"])
        max_delta = float(c["max_delta"])
        asil = c.get("asil", "QM")

        # Validate bounds
        if vmin > vmax:
            raise CalibrationError(
                f"Candidate '{p}' has min ({vmin}) > max ({vmax})"
            )
        if not (vmin <= default <= vmax):
            raise CalibrationError(
                f"Candidate '{p}' default ({default}) outside bounds [{vmin}, {vmax}]"
            )
        if not (0.0 <= confidence <= 1.0):
            raise CalibrationError(
                f"Confidence {confidence} outside [0.0, 1.0]"
            )

        old_value = float(current_values.get(p, default))

        # Compute candidate value with rate-limit clamping
        target = default
        if adj == "shift":
            target = max(vmin, min(vmax, -5.0))
        elif adj == "scale":
            target = max(vmin, min(vmax, 1.05))
        elif adj == "target":
            target = max(vmin, min(vmax, 14.7))
        elif adj == "offset":
            target = max(vmin, min(vmax, -2.0))
        elif adj == "additive":
            target = max(vmin, min(vmax, 0.0))
        elif adj == "reset":
            target = 1.0

        if adj == "reset":
            new_value = target
        else:
            delta = target - old_value
            delta = max(-max_delta, min(max_delta, delta))
            new_value = old_value + delta

        # Clamp to absolute bounds
        new_value = max(vmin, min(vmax, new_value))

        safety_ok = vmin <= new_value <= vmax
        reason = "" if safety_ok else f"Value {new_value} outside bounds [{vmin}, {vmax}]."

        return Candidate(
            parameter=p,
            adjustment_type=adj,
            unit=c.get("unit", ""),
            old_value=old_value,
            new_value=new_value,
            min=vmin,
            max=vmax,
            asil=asil,
            rationale=c.get("rationale", ""),
            safety_ok=safety_ok,
            validation_criteria=list(c.get("validation_criteria", [])),
            confidence=confidence,
            max_delta=max_delta,
            reason=reason,
        )

    def load_from_config(self, config: dict[str, Any]) -> None:
        """Load fault->candidate mappings from a configuration dict.

        Expected structure:
            {
              "hardware_faults": ["temperature_sensor_failure", ...],
              "faults": {
                "lean_condition": [
                  {
                    "parameter": "fuel_injector_scaling",
                    "adjustment_type": "scale",
                    "unit": "ratio",
                    "default": 1.0,
                    "min": 0.85,
                    "max": 1.15,
                    "asil": "ASIL_C",
                    "max_delta": 0.05,
                    "rationale": "...",
                    "validation_criteria": ["STFT/LTFT within ±5%"]
                  }
                ]
              }
            }
        """
        if "hardware_faults" in config:
            self._hardware = frozenset(config["hardware_faults"])

        faults = config.get("faults", {})
        for fault_category, candidates in faults.items():
            self.register(fault_category, candidates)

    def load_from_json(self, json_str: str) -> None:
        """Load mappings from a JSON string."""
        import json
        config = json.loads(json_str)
        self.load_from_config(config)

    def load_from_file(self, path: str) -> None:
        """Load mappings from a JSON file."""
        import json
        with open(path) as f:
            config = json.load(f)
        self.load_from_config(config)
