"""Tests for Member 3 configuration loading (ECU-agnostic)."""

import json
import os
import tempfile

import pytest

from recommend import Engine


def test_load_from_config_dict():
    """Load fault->candidate mappings from a config dict."""
    eng = Engine()
    config = {
        "hardware_faults": ["temperature_sensor_failure"],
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
                    "rationale": "Increase fuel delivery",
                    "validation_criteria": ["STFT/LTFT within ±5%"],
                }
            ]
        },
    }
    eng.load_from_config(config)

    diagnosis = {
        "fault_category": "lean_condition",
        "confidence": 0.81,
        "is_calibration_plausible": True,
    }
    rec = eng.recommend(diagnosis)
    assert not rec.rejected
    assert len(rec.candidates) == 1
    assert rec.candidates[0].parameter == "fuel_injector_scaling"
    assert rec.candidates[0].asil == "ASIL_C"

    # Hardware fault is registered
    assert eng.is_hardware_fault("temperature_sensor_failure")


def test_load_from_json_string():
    """Load mappings from a JSON string."""
    eng = Engine()
    json_str = json.dumps({
        "faults": {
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
                    "rationale": "Shift coolant temp reading",
                    "validation_criteria": ["Coolant temp within 80-100°C"],
                }
            ]
        }
    })
    eng.load_from_json(json_str)

    diagnosis = {
        "fault_category": "engine_overheat",
        "confidence": 0.85,
        "is_calibration_plausible": True,
    }
    rec = eng.recommend(diagnosis)
    assert not rec.rejected
    assert rec.candidates[0].parameter == "temp_offset"


def test_load_from_json_file(tmp_path):
    """Load mappings from a JSON file."""
    config = {
        "faults": {
            "idle_speed_hunt": [
                {
                    "parameter": "idle_speed_setpoint",
                    "adjustment_type": "setpoint",
                    "unit": "RPM",
                    "default": 800.0,
                    "min": 600.0,
                    "max": 1200.0,
                    "asil": "ASIL_B",
                    "max_delta": 50.0,
                    "rationale": "Adjust idle speed target",
                    "validation_criteria": ["Stable idle RPM"],
                }
            ]
        }
    }
    config_file = tmp_path / "calibration_map.json"
    config_file.write_text(json.dumps(config))

    eng = Engine()
    eng.load_from_file(str(config_file))

    diagnosis = {
        "fault_category": "idle_speed_hunt",
        "confidence": 0.80,
        "is_calibration_plausible": True,
    }
    rec = eng.recommend(diagnosis)
    assert not rec.rejected
    assert rec.candidates[0].parameter == "idle_speed_setpoint"
    assert rec.candidates[0].min == 600.0
    assert rec.candidates[0].max == 1200.0


def test_register_invalid_candidate():
    """Registering a candidate with missing keys raises CalibrationError."""
    from exceptions import CalibrationError
    eng = Engine()
    with pytest.raises(CalibrationError):
        eng.register("bad_fault", [
            {
                "parameter": "bad_param",
                "adjustment_type": "scale",
                # missing min, max, asil, etc.
            }
        ])


def test_register_out_of_bounds_default():
    """Registering a candidate with default outside bounds raises CalibrationError."""
    from exceptions import CalibrationError
    eng = Engine()
    with pytest.raises(CalibrationError):
        eng.register("bad_fault", [
            {
                "parameter": "bad_param",
                "adjustment_type": "scale",
                "default": 5.0,
                "min": 0.0,
                "max": 1.0,
                "asil": "ASIL_A",
                "max_delta": 0.1,
                "rationale": "Test",
                "validation_criteria": ["Test"],
            }
        ])
