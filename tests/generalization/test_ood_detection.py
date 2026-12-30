import numpy as np
import pandas as pd
import pytest

from src.generalization.ood_detection import OODDetector


@pytest.fixture
def datasets():
    rng = np.random.default_rng(42)

    training = pd.DataFrame({
        "engine_temp": rng.normal(90, 2, 200),
        "engine_rpm": rng.normal(2000, 100, 200),
        "vehicle_speed": rng.normal(60, 5, 200),
    })

    validation = pd.DataFrame({
        "engine_temp": rng.normal(90, 2, 100),
        "engine_rpm": rng.normal(2000, 100, 100),
        "vehicle_speed": rng.normal(60, 5, 100),
    })

    unusual = pd.DataFrame({
        "engine_temp": [180.0],
        "engine_rpm": [7000.0],
        "vehicle_speed": [220.0],
    })

    return training, validation, unusual


def test_detector_fits_and_calibrates(datasets):
    training, validation, _ = datasets

    detector = OODDetector(
        ["engine_temp", "engine_rpm", "vehicle_speed"]
    )

    detector.fit(training)
    threshold = detector.calibrate(validation)

    assert np.isfinite(threshold)


def test_detector_identifies_unusual_observation(datasets):
    training, validation, unusual = datasets

    detector = OODDetector(
        ["engine_temp", "engine_rpm", "vehicle_speed"]
    )
    detector.fit(training)
    detector.calibrate(validation)

    result = detector.predict(unusual)

    assert result.predictions.iloc[0]["status"] == "OUT_OF_DISTRIBUTION"


def test_detector_accepts_normal_observations(datasets):
    training, validation, _ = datasets

    detector = OODDetector(
        ["engine_temp", "engine_rpm", "vehicle_speed"]
    )
    detector.fit(training)
    detector.calibrate(validation)

    result = detector.predict(training.iloc[:10])

    assert len(result.predictions) == 10
    assert set(result.predictions["status"]).issubset({
        "IN_DISTRIBUTION",
        "OUT_OF_DISTRIBUTION",
    })


def test_prediction_requires_calibration(datasets):
    training, _, _ = datasets

    detector = OODDetector(
        ["engine_temp", "engine_rpm", "vehicle_speed"]
    )
    detector.fit(training)

    with pytest.raises(RuntimeError):
        detector.predict(training.iloc[:5])


def test_missing_feature_is_rejected(datasets):
    training, validation, _ = datasets

    detector = OODDetector(["engine_temp", "engine_rpm"])
    detector.fit(training)
    detector.calibrate(validation)

    with pytest.raises(ValueError, match="Missing required"):
        detector.predict(pd.DataFrame({"engine_temp": [90]}))


def test_infinite_values_are_rejected(datasets):
    training, validation, _ = datasets

    detector = OODDetector(["engine_temp", "engine_rpm"])
    detector.fit(training)
    detector.calibrate(validation)

    invalid = pd.DataFrame({
        "engine_temp": [np.inf],
        "engine_rpm": [2000],
    })

    with pytest.raises(ValueError, match="infinite"):
        detector.predict(invalid)


def test_missing_values_are_imputed(datasets):
    training, validation, _ = datasets

    detector = OODDetector(["engine_temp", "engine_rpm"])
    detector.fit(training)
    detector.calibrate(validation)

    incoming = pd.DataFrame({
        "engine_temp": [np.nan],
        "engine_rpm": [2000],
    })

    result = detector.predict(incoming)

    assert len(result.predictions) == 1


def test_duplicate_features_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        OODDetector(["engine_temp", "engine_temp"])
