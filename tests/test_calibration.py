"""Tests for Member 3 calibration data model."""

import pytest

from calibration import Change, Package, new_version
from exceptions import CalibrationError, SafetyError


def test_change_valid():
    c = Change(
        parameter="fuel_injector_scaling",
        adjustment_type="scale",
        old_value=1.0,
        new_value=1.05,
        unit="ratio",
        min=0.85,
        max=1.15,
        asil="ASIL_C",
        confidence=0.81,
        safety_ok=True,
        validation_criteria=["STFT/LTFT within ±5%"],
    )
    assert c.new_value == 1.05
    assert c.safety_ok is True


def test_change_out_of_bounds():
    with pytest.raises(CalibrationError):
        Change(
            parameter="fuel_injector_scaling",
            adjustment_type="scale",
            old_value=1.0,
            new_value=2.0,
            unit="ratio",
            min=0.85,
            max=1.15,
            asil="ASIL_C",
        )


def test_change_invalid_asil():
    with pytest.raises(CalibrationError):
        Change(
            parameter="temp_offset",
            adjustment_type="shift",
            old_value=0.0,
            new_value=5.0,
            unit="°C",
            min=-20.0,
            max=20.0,
            asil="INVALID",
        )


def test_change_invalid_adjustment_type():
    with pytest.raises(CalibrationError):
        Change(
            parameter="temp_offset",
            adjustment_type="invalid_type",
            old_value=0.0,
            new_value=5.0,
            unit="°C",
            min=-20.0,
            max=20.0,
        )


def test_package_lifecycle():
    pkg = Package(
        version="1.0.0",
        timestamp="2026-01-01T00:00:00+00:00",
        ecu_id="bench-01",
        fault_category="lean_condition",
    )
    assert pkg.is_proposed
    assert not pkg.is_approved

    pkg.snapshot({"fuel_injector_scaling": 1.0})
    assert pkg.rollback_target == "1.0.0"

    pkg.approve("Member-4", ["bounds-ok"], asil="ASIL_C")
    assert pkg.is_approved

    pkg.mark_applied()
    assert pkg.is_applied

    pkg.mark_rolled_back()
    assert pkg.is_rolled_back


def test_package_reject():
    pkg = Package(
        version="1.0.0",
        timestamp="2026-01-01T00:00:00+00:00",
        ecu_id="bench-01",
        fault_category="lean_condition",
    )
    pkg.reject("unsafe bounds")
    assert pkg.is_rejected

    with pytest.raises(SafetyError):
        pkg.mark_applied()


def test_new_version():
    assert new_version() == "1.0.0"
    assert new_version("1.0.0") == "1.0.1"
    assert new_version("2.5.9") == "2.5.10"


def test_package_json_roundtrip():
    pkg = Package(
        version="1.0.0",
        timestamp="2026-01-01T00:00:00+00:00",
        ecu_id="bench-01",
        fault_category="lean_condition",
    )
    json_str = pkg.to_json()
    pkg2 = Package.from_json(json_str)
    assert pkg2.version == pkg.version
    assert pkg2.ecu_id == pkg.ecu_id
    assert pkg2.fault_category == pkg.fault_category
