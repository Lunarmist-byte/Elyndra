"""Tests for Member 3 recommendation engine."""

import pytest

from calibration import Change
from recommend import Candidate, Engine


def test_recommend_calibration_fault():
    eng = Engine()
    # Register a mapping first (production loads from A2L/config)
    eng.register("lean_condition", [
        {
            "parameter": "fuel_injector_scaling",
            "adjustment_type": "scale",
            "unit": "ratio",
            "default": 1.0,
            "min": 0.85,
            "max": 1.15,
            "asil": "ASIL_C",
            "max_delta": 0.05,
            "rationale": "Increase fuel delivery",
            "validation_criteria": ["STFT/LTFT within ±5%"],
        }
    ])
    diagnosis = {
        "fault_category": "lean_condition",
        "confidence": 0.81,
        "is_calibration_plausible": True,
    }
    rec = eng.recommend(diagnosis)
    assert not rec.rejected
    assert len(rec.candidates) > 0
    assert rec.confidence == 0.81

    for c in rec.candidates:
        assert c.safety_ok
        assert c.min <= c.new_value <= c.max
        assert c.max_delta > 0


def test_recommend_hardware_fault():
    eng = Engine()
    diagnosis = {
        "fault_category": "temperature_sensor_failure",
        "confidence": 0.95,
        "is_calibration_plausible": False,
    }
    rec = eng.recommend(diagnosis)
    assert rec.rejected
    assert "physical repair" in rec.reject_reason


def test_recommend_not_plausible():
    eng = Engine()
    diagnosis = {
        "fault_category": "lean_condition",
        "confidence": 0.81,
        "is_calibration_plausible": False,
    }
    rec = eng.recommend(diagnosis)
    assert rec.rejected


def test_recommend_unknown_fault():
    eng = Engine()
    diagnosis = {
        "fault_category": "unknown_fault",
        "confidence": 0.5,
        "is_calibration_plausible": True,
    }
    rec = eng.recommend(diagnosis)
    assert rec.rejected
    assert "No calibration mapping" in rec.reject_reason


def test_candidate_to_change():
    c = Candidate(
        parameter="temp_offset",
        adjustment_type="shift",
        unit="°C",
        old_value=0.0,
        new_value=-5.0,
        min=-20.0,
        max=20.0,
        asil="ASIL_B",
        rationale="Test",
        safety_ok=True,
        validation_criteria=["Coolant temp ok"],
        confidence=0.8,
        max_delta=5.0,
    )
    ch = c.to_change()
    assert isinstance(ch, Change)
    assert ch.parameter == "temp_offset"
    assert ch.new_value == -5.0
    assert ch.asil == "ASIL_B"


def test_engine_register():
    eng = Engine()
    new_cands = [
        {
            "parameter": "test_param",
            "adjustment_type": "offset",
            "unit": "units",
            "default": 0.0,
            "min": -10.0,
            "max": 10.0,
            "asil": "ASIL_A",
            "max_delta": 1.0,
            "rationale": "Test param",
            "validation_criteria": ["Test ok"],
        }
    ]
    eng.register("new_fault", new_cands)

    diagnosis = {
        "fault_category": "new_fault",
        "confidence": 0.7,
        "is_calibration_plausible": True,
    }
    rec = eng.recommend(diagnosis)
    assert not rec.rejected
    assert len(rec.candidates) == 1
    assert rec.candidates[0].parameter == "test_param"
