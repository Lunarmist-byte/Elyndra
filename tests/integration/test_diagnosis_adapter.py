import pandas as pd
import pytest

from src.integration.diagnosis_adapter import DiagnosisAdapter


def test_adapter_selects_features_in_expected_order():
    received = {}

    def fake_model(data):
        received["columns"] = list(data.columns)
        return {"fault": "none", "confidence": 0.98}

    adapter = DiagnosisAdapter(
        predictor=fake_model,
        feature_columns=["engine_rpm", "vehicle_speed"],
    )

    data = pd.DataFrame({
        "vehicle_speed": [40],
        "unrelated_column": [100],
        "engine_rpm": [1500],
    })

    result = adapter(data)

    assert received["columns"] == ["engine_rpm", "vehicle_speed"]
    assert result["fault"] == "none"
    assert result["confidence"] == 0.98


def test_adapter_rejects_missing_features():
    adapter = DiagnosisAdapter(
        predictor=lambda data: {"fault": "none"},
        feature_columns=["engine_rpm", "vehicle_speed"],
    )

    data = pd.DataFrame({"engine_rpm": [1500]})

    with pytest.raises(ValueError, match="Missing model features"):
        adapter(data)


def test_adapter_rejects_invalid_model_output():
    adapter = DiagnosisAdapter(
        predictor=lambda data: ["normal"],
        feature_columns=["engine_rpm"],
    )

    data = pd.DataFrame({"engine_rpm": [1500]})

    with pytest.raises(TypeError, match="must return a mapping"):
        adapter(data)


def test_adapter_rejects_missing_values():
    adapter = DiagnosisAdapter(
        predictor=lambda data: {"fault": "none"},
        feature_columns=["engine_rpm"],
    )

    data = pd.DataFrame({"engine_rpm": [None]})

    with pytest.raises(ValueError, match="missing values"):
        adapter(data)
