import pytest
import pandas as pd

from src.generalization.ood_detection import OODResult
from src.integration.vehicle_pipeline import VehiclePipeline


class FakeOODDetector:
    def __init__(self, status):
        self.status = status

    def predict(self, data):
        predictions = pd.DataFrame(
            {
                "anomaly_score": [0.1] * len(data),
                "threshold": [0.5] * len(data),
                "status": [self.status] * len(data),
            },
            index=data.index,
        )
        return OODResult(predictions, threshold=0.5)


def sample_data():
    return pd.DataFrame(
        {
            "engine_rpm": [1500, 1600],
            "vehicle_speed": [40, 45],
        }
    )


def test_normal_data_completes_pipeline():
    diagnosis_called = []
    safety_called = []

    def diagnose(data):
        diagnosis_called.append(True)
        return {"fault": "none"}

    def validate(result):
        safety_called.append(True)
        return True

    pipeline = VehiclePipeline(
        FakeOODDetector("IN_DISTRIBUTION"),
        diagnose,
        validate,
    )

    result = pipeline.process(sample_data())

    assert result.status == "COMPLETED"
    assert result.safety_approved is True
    assert diagnosis_called
    assert safety_called


def test_ood_data_is_rejected_before_diagnosis():
    diagnosis_called = []

    def diagnose(data):
        diagnosis_called.append(True)
        return {"fault": "none"}

    pipeline = VehiclePipeline(
        FakeOODDetector("OUT_OF_DISTRIBUTION"),
        diagnose,
        lambda result: True,
    )

    result = pipeline.process(sample_data())

    assert result.status == "REJECTED_OOD"
    assert result.diagnosis is None
    assert not diagnosis_called


def test_safety_rejection_blocks_completion():
    pipeline = VehiclePipeline(
        FakeOODDetector("IN_DISTRIBUTION"),
        lambda data: {"fault": "critical"},
        lambda result: False,
    )

    result = pipeline.process(sample_data())

    assert result.status == "REJECTED_SAFETY"
    assert result.safety_approved is False
    assert result.diagnosis == {"fault": "critical"}


def test_pipeline_works_with_diagnosis_adapter():
    from src.integration.diagnosis_adapter import DiagnosisAdapter

    def fake_model(data):
        return {
            "fault": "none",
            "confidence": 0.98,
        }

    adapter = DiagnosisAdapter(
        predictor=fake_model,
        feature_columns=["engine_rpm", "vehicle_speed"],
    )

    pipeline = VehiclePipeline(
        FakeOODDetector("IN_DISTRIBUTION"),
        adapter,
        lambda result: result["confidence"] >= 0.90,
    )

    result = pipeline.process(sample_data())

    assert result.status == "COMPLETED"
    assert result.diagnosis["fault"] == "none"
    assert result.safety_approved is True


def test_safety_validator_must_return_explicit_boolean():
    pipeline = VehiclePipeline(
        FakeOODDetector("IN_DISTRIBUTION"),
        lambda data: {"fault": "none"},
        lambda diagnosis: "REJECTED",
    )

    with pytest.raises(TypeError, match="explicit boolean"):
        pipeline.process(sample_data())
