import pytest

from src.safety.post_calibration_monitor import PostCalibrationMonitor


@pytest.fixture
def monitor():
    return PostCalibrationMonitor({
        "engine_temperature": {"minimum": 50, "maximum": 110},
        "fuel_pressure": {"minimum": 20, "maximum": 80},
    })


def test_safe_measurements_pass(monitor):
    result = monitor.evaluate({
        "engine_temperature": 90,
        "fuel_pressure": 45,
    })

    assert result["status"] == "MONITORING_OK"
    assert result["rollback_recommended"] is False


def test_out_of_range_measurement_recommends_rollback(monitor):
    result = monitor.evaluate({
        "engine_temperature": 120,
        "fuel_pressure": 45,
    })

    assert result["status"] == "MONITORING_ALERT"
    assert result["rollback_recommended"] is True


def test_missing_measurement_is_invalid(monitor):
    result = monitor.evaluate({
        "engine_temperature": 90,
    })

    assert result["status"] == "MONITORING_INVALID"
    assert result["rollback_recommended"] is True


@pytest.mark.parametrize("value", ["invalid", None, float("nan"), float("inf"), True])
def test_invalid_measurement_is_rejected(monitor, value):
    result = monitor.evaluate({
        "engine_temperature": value,
        "fuel_pressure": 45,
    })

    assert result["status"] == "MONITORING_INVALID"
    assert result["rollback_recommended"] is True


def test_measurement_at_limits_is_accepted(monitor):
    result = monitor.evaluate({
        "engine_temperature": 50,
        "fuel_pressure": 80,
    })

    assert result["status"] == "MONITORING_OK"


def test_invalid_configuration_is_rejected():
    with pytest.raises(ValueError):
        PostCalibrationMonitor({})

    with pytest.raises(ValueError):
        PostCalibrationMonitor({
            "temperature": {"minimum": 100, "maximum": 50}
        })


def test_non_mapping_measurements_are_rejected(monitor):
    result = monitor.evaluate([90, 45])

    assert result["status"] == "MONITORING_INVALID"
    assert result["rollback_recommended"] is True
