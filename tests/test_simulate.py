"""Tests for Member 3 offline simulation."""

import pytest

from calibration import Change, Package
from simulate import Simulator


def test_simulate_scale():
    sim = Simulator({"fuel_injector_scaling": 1.0})
    pkg = Package(
        version="1.0.0",
        timestamp="2026-01-01T00:00:00+00:00",
        ecu_id="bench-01",
        fault_category="lean_condition",
        changes=[
            Change(
                parameter="fuel_injector_scaling",
                adjustment_type="scale",
                old_value=1.0,
                new_value=1.05,
                unit="ratio",
                min=0.85,
                max=1.15,
                asil="ASIL_C",
                safety_ok=True,
                validation_criteria=["STFT/LTFT within ±5%"],
                confidence=0.81,
                max_delta=0.05,
            )
        ],
    )
    result = sim.evaluate(pkg)
    assert result.passed
    assert result.after["fuel_injector_scaling"] == pytest.approx(1.05)
    assert result.deltas["fuel_injector_scaling"] == pytest.approx(0.05)


def test_simulate_shift():
    sim = Simulator({"temp_offset": 0.0})
    pkg = Package(
        version="1.0.0",
        timestamp="2026-01-01T00:00:00+00:00",
        ecu_id="bench-01",
        fault_category="engine_overheat",
        changes=[
            Change(
                parameter="temp_offset",
                adjustment_type="shift",
                old_value=0.0,
                new_value=-5.0,
                unit="°C",
                min=-20.0,
                max=20.0,
                asil="ASIL_B",
                safety_ok=True,
                validation_criteria=["Coolant temp within 80-100°C"],
                confidence=0.8,
                max_delta=5.0,
            )
        ],
    )
    result = sim.evaluate(pkg)
    assert result.passed
    assert result.after["temp_offset"] == -5.0


def test_simulate_rate_limit():
    """Changes should be clamped by max_delta."""
    sim = Simulator({"fuel_injector_scaling": 1.0})
    pkg = Package(
        version="1.0.0",
        timestamp="2026-01-01T00:00:00+00:00",
        ecu_id="bench-01",
        fault_category="lean_condition",
        changes=[
            Change(
                parameter="fuel_injector_scaling",
                adjustment_type="offset",
                old_value=1.0,
                new_value=1.1,
                unit="ratio",
                min=0.85,
                max=1.15,
                asil="ASIL_C",
                safety_ok=True,
                validation_criteria=["STFT/LTFT within ±5%"],
                confidence=0.81,
                max_delta=0.05,
            )
        ],
    )
    result = sim.evaluate(pkg)
    assert result.after["fuel_injector_scaling"] == pytest.approx(1.05)


def test_simulate_side_effects():
    sim = Simulator({"fuel_injector_scaling": 1.0, "air_fuel_ratio_target": 14.7},
                    side_effect_threshold=0.01)
    pkg = Package(
        version="1.0.0",
        timestamp="2026-01-01T00:00:00+00:00",
        ecu_id="bench-01",
        fault_category="lean_condition",
        changes=[
            Change(
                parameter="fuel_injector_scaling",
                adjustment_type="scale",
                old_value=1.0,
                new_value=1.1,
                unit="ratio",
                min=0.85,
                max=1.15,
                asil="ASIL_C",
                safety_ok=True,
                validation_criteria=["STFT/LTFT within ±5%"],
                confidence=0.81,
                max_delta=0.1,
            )
        ],
    )
    result = sim.evaluate(pkg)
    assert result.side_effects, "Expected side effects from coupling"
    assert result.side_effects[0][0] == "air_fuel_ratio_target"
