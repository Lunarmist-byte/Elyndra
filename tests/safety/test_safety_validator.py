import pytest

from src.safety.safety_validator import SafetyValidator


@pytest.fixture
def validator():
    return SafetyValidator(
        parameter_limits={
            "torque_limit": (10.0, 100.0),
            "fuel_limit": (1.0, 20.0),
        },
        max_step_sizes={
            "torque_limit": 10.0,
            "fuel_limit": 2.0,
        },
    )


@pytest.fixture
def proposal():
    return {
        "current_values": {
            "torque_limit": 50.0,
            "fuel_limit": 10.0,
        },
        "proposed_values": {
            "torque_limit": 55.0,
            "fuel_limit": 11.0,
        },
        "compatible_vehicles": ["VEHICLE_001"],
    }


@pytest.fixture
def vehicle_info():
    return {"vehicle_id": "VEHICLE_001"}


def test_valid_authorized_proposal_is_approved(
    validator, proposal, vehicle_info
):
    result = validator.validate(proposal, vehicle_info, authorized=True)

    assert result["decision"] == "APPROVED"
    assert result["reasons"] == []


def test_unauthorized_proposal_is_rejected(
    validator, proposal, vehicle_info
):
    result = validator.validate(proposal, vehicle_info, authorized=False)

    assert result["decision"] == "REJECTED"
    assert any("authorization" in reason.lower()
               for reason in result["reasons"])


def test_incompatible_vehicle_is_rejected(
    validator, proposal, vehicle_info
):
    vehicle_info["vehicle_id"] = "VEHICLE_999"

    result = validator.validate(proposal, vehicle_info, authorized=True)

    assert result["decision"] == "REJECTED"


def test_parameter_outside_safety_range_is_rejected(
    validator, proposal, vehicle_info
):
    proposal["proposed_values"]["torque_limit"] = 150.0

    result = validator.validate(proposal, vehicle_info, authorized=True)

    assert result["decision"] == "REJECTED"


def test_excessive_parameter_step_is_rejected(
    validator, proposal, vehicle_info
):
    proposal["proposed_values"]["torque_limit"] = 70.0

    result = validator.validate(proposal, vehicle_info, authorized=True)

    assert result["decision"] == "REJECTED"


def test_missing_parameter_is_rejected(
    validator, proposal, vehicle_info
):
    del proposal["proposed_values"]["fuel_limit"]

    result = validator.validate(proposal, vehicle_info, authorized=True)

    assert result["decision"] == "REJECTED"


def test_unknown_parameter_is_rejected(
    validator, proposal, vehicle_info
):
    proposal["current_values"]["unknown"] = 5.0
    proposal["proposed_values"]["unknown"] = 5.5

    result = validator.validate(proposal, vehicle_info, authorized=True)

    assert result["decision"] == "REJECTED"


def test_non_numeric_parameter_is_rejected(
    validator, proposal, vehicle_info
):
    proposal["proposed_values"]["torque_limit"] = "invalid"

    result = validator.validate(proposal, vehicle_info, authorized=True)

    assert result["decision"] == "REJECTED"


def test_audit_information_is_returned(
    validator, proposal, vehicle_info
):
    result = validator.validate(proposal, vehicle_info, authorized=True)

    assert "timestamp_utc" in result["audit"]
    assert result["audit"]["vehicle_id"] == "VEHICLE_001"
    assert result["audit"]["authorized"] is True


def test_missing_authorization_fails_closed(
    validator, proposal, vehicle_info
):
    result = validator.validate(proposal, vehicle_info, authorized=None)

    assert result["decision"] == "REJECTED"


def test_invalid_limit_configuration_is_rejected():
    with pytest.raises(ValueError):
        SafetyValidator(
            parameter_limits={"torque_limit": (100.0, 10.0)},
            max_step_sizes={"torque_limit": 5.0},
        )
