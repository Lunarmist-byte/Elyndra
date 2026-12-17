"""Member 3 - Calibration recommendation engine.

Turns a Member 2 fault diagnosis into bounded calibration candidates through a
pluggable fault->candidate registry. Hardware / non-calibration faults are
rejected outright.

SAFETY NOTICE: This module recommends bounded calibration candidates only.
It does NOT authorize or perform any live ECU write.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from calibration import Change
from exceptions import CalibrationError


DEFAULT_MAP: dict[str, list[dict[str, Any]]] = {
    "engine_overheat": [
        {
            "parameter": "temp_offset",
            "adjustment_type": "shift",
            "unit": "°C",
            "default": 0.0,
            "min": -20.0,
            "max": 20.0,
            "asil": "ASIL_B",
            "max_delta": 5.0,
            "rationale": "Shift coolant temperature sensor reading to correct offset.",
            "validation": ["Coolant temp within 80-100°C", "No DTC P0128 after update"],
        },
        {
            "parameter": "iat_calibration_offset",
            "adjustment_type": "additive",
            "unit": "°C",
            "default": 0.0,
            "min": -10.0,
            "max": 10.0,
            "asil": "ASIL_B",
            "max_delta": 5.0,
            "rationale": "Intake air temperature compensation affects fuel/air density.",
            "validation": ["Coolant temp within 80-100°C", "No new DTCs"],
        },
    ],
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
            "rationale": "Increase fuel delivery to correct lean mixture.",
            "validation": ["STFT/LTFT within ±5%", "No P0171/P0172 DTCs"],
        },
        {
            "parameter": "fuel_pressure_offset",
            "adjustment_type": "additive",
            "unit": "psi",
            "default": 0.0,
            "min": -5.0,
            "max": 5.0,
            "asil": "ASIL_C",
            "max_delta": 2.0,
            "rationale": "Adjust fuel rail pressure.",
            "validation": ["Fuel trims near 0 at part throttle"],
        },
        {
            "parameter": "air_fuel_ratio_target",
            "adjustment_type": "target",
            "unit": "AFR",
            "default": 14.7,
            "min": 12.0,
            "max": 16.5,
            "asil": "ASIL_C",
            "max_delta": 0.5,
            "rationale": "Adjust stoichiometric AFR target.",
            "validation": ["STFT/LTFT within ±5%"],
        },
    ],
    "throttle_response_delay": [
        {
            "parameter": "throttle_position_calibration",
            "adjustment_type": "offset",
            "unit": "%",
            "default": 0.0,
            "min": -5.0,
            "max": 5.0,
            "asil": "ASIL_B",
            "max_delta": 2.0,
            "rationale": "Offset throttle position sensor reading.",
            "validation": ["Throttle follows pedal within 100ms"],
        },
        {
            "parameter": "pedal_learning_reset",
            "adjustment_type": "reset",
            "unit": "bool",
            "default": 0.0,
            "min": 0.0,
            "max": 1.0,
            "asil": "ASIL_B",
            "max_delta": 1.0,
            "rationale": "Reset accelerator pedal angle learning.",
            "validation": ["Linear throttle vs pedal relationship"],
        },
        {
            "parameter": "ignition_timing_offset",
            "adjustment_type": "offset",
            "unit": "degrees",
            "default": 0.0,
            "min": -5.0,
            "max": 5.0,
            "asil": "ASIL_B",
            "max_delta": 1.0,
            "rationale": "Advance timing for quicker tip-in response.",
            "validation": ["No knocking, smooth tip-in"],
        },
    ],
    "intermittent_misfire": [
        {
            "parameter": "ignition_timing_offset",
            "adjustment_type": "offset",
            "unit": "degrees",
            "default": 0.0,
            "min": -5.0,
            "max": 5.0,
            "asil": "ASIL_C",
            "max_delta": 1.0,
            "rationale": "Per-cylinder timing adjustment to reduce misfire.",
            "validation": ["Misfire counter reduced", "Smooth idle"],
        },
        {
            "parameter": "fuel_injector_scaling",
            "adjustment_type": "scale",
            "unit": "ratio",
            "default": 1.0,
            "min": 0.85,
            "max": 1.15,
            "asil": "ASIL_C",
            "max_delta": 0.05,
            "rationale": "Per-cylinder fuel scaling for complete combustion.",
            "validation": ["Reduced emissions", "No misfire DTCs"],
        },
        {
            "parameter": "fuel_pressure_offset",
            "adjustment_type": "additive",
            "unit": "psi",
            "default": 0.0,
            "min": -5.0,
            "max": 5.0,
            "asil": "ASIL_C",
            "max_delta": 2.0,
            "rationale": "Fuel pressure for proper atomization.",
            "validation": ["Misfire counter reduced"],
        },
    ],
    "transmission_shift_quality": [
        {
            "parameter": "fuel_pressure_offset",
            "adjustment_type": "additive",
            "unit": "psi",
            "default": 0.0,
            "min": -5.0,
            "max": 5.0,
            "asil": "ASIL_B",
            "max_delta": 2.0,
            "rationale": "Line pressure for firm but smooth shifts.",
            "validation": ["No harsh shifts, no slip", "Normal shift timing"],
        },
        {
            "parameter": "ignition_timing_offset",
            "adjustment_type": "offset",
            "unit": "degrees",
            "default": 0.0,
            "min": -5.0,
            "max": 5.0,
            "asil": "ASIL_B",
            "max_delta": 1.0,
            "rationale": "Torque gap reduction during shifts.",
            "validation": ["No TCC flare"],
        },
    ],
}

HARDWARE_FAULTS: frozenset[str] = frozenset({
    "temperature_sensor_failure",
    "speed_sensor_failure",
    "maf_sensor_contamination",
    "throttle_position_sensor_drift",
    "compression_loss",
    "open_circuit_sensor",
    "wiring_fault",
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

    The fault->candidate map is injectable; pass `map_data` to override or
    extend the default mappings without editing this file.
    """

    def __init__(
        self,
        map_data: dict[str, list[dict[str, Any]]] | None = None,
        hardware_faults: frozenset[str] | None = None,
        max_confidence_for_auto_apply: float = 0.90,
    ):
        self._map = dict(map_data or DEFAULT_MAP)
        self._hardware = frozenset(hardware_faults or HARDWARE_FAULTS)
        self.max_confidence_for_auto_apply = max_confidence_for_auto_apply

    def register(self, fault_category: str, candidates: list[dict[str, Any]]) -> None:
        """Add or replace calibration candidates for a fault category."""
        self._map[fault_category] = list(candidates)

    def mark_hardware(self, fault_category: str) -> None:
        """Classify a fault as requiring physical repair (rejected by default)."""
        object.__setattr__(self, "_hardware", self._hardware | {fault_category})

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

        if not plausible or fault in self._hardware:
            rec.rejected = True
            rec.reject_reason = (
                "Not a calibration fault; requires physical repair or sensor replacement."
            )
            return rec

        cands = self._map.get(fault, [])
        if not cands:
            rec.rejected = True
            rec.reject_reason = f"No calibration mapping for fault '{fault}'."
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
        vmin = float(c.get("min", default))
        vmax = float(c.get("max", default))
        max_delta = float(c.get("max_delta", abs(vmax - vmin)))
        asil = c.get("asil", "QM")

        old_value = float(current_values.get(p, default))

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
            validation_criteria=list(c.get("validation", [])),
            confidence=confidence,
            max_delta=max_delta,
            reason=reason,
        )


def register_default_hardware_faults(eng: Engine) -> None:
    """Register default hardware faults (sensor failure, wiring, etc.)."""
    faults = [
        "temperature_sensor_failure",
        "speed_sensor_failure",
        "maf_sensor_contamination",
        "throttle_position_sensor_drift",
        "compression_loss",
        "open_circuit_sensor",
        "wiring_fault",
        "mechanical_fault",
    ]
    for f in faults:
        eng.mark_hardware(f)
