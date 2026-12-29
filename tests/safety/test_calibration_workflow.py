from datetime import datetime, timezone

import pytest

from src.safety.authorization import AuthorizationManager
from src.safety.calibration_workflow import CalibrationSafetyWorkflow
from src.safety.communication_guard import CommunicationGuard
from src.safety.post_calibration_monitor import PostCalibrationMonitor
from src.safety.rollback_manager import RollbackManager
from src.safety.safety_validator import SafetyValidator


@pytest.fixture
def setup_workflow():
    initial = {"torque": 100.0, "fuel_pressure": 40.0}

    workflow = CalibrationSafetyWorkflow(
        authorization_manager=AuthorizationManager(),
        safety_validator=SafetyValidator(
            parameter_limits={
                "torque": (50, 150),
                "fuel_pressure": (20, 80),
            },
            max_step_sizes={
                "torque": 10,
                "fuel_pressure": 10,
            },
        ),
        communication_guard=CommunicationGuard(max_age_seconds=2),
        rollback_manager=RollbackManager(initial),
        post_calibration_monitor=PostCalibrationMonitor({
            "engine_temperature": {"minimum": 50, "maximum": 110},
        }),
        approved_users={"operator1"},
    )

    now = datetime.now(timezone.utc)
    heartbeat = now

    authorization = {
        "user_id": "operator1",
        "approved": True,
        "operation": "CALIBRATION",
    }

    proposal = {
        "current_values": initial,
        "proposed_values": {
            "torque": 105.0,
            "fuel_pressure": 45.0,
        },
        "compatible_vehicles": ["VEHICLE_001"],
    }

    vehicle_info = {"vehicle_id": "VEHICLE_001"}

    return {
        "workflow": workflow,
        "now": now,
        "heartbeat": heartbeat,
        "authorization": authorization,
        "proposal": proposal,
        "vehicle_info": vehicle_info,
        "configuration": proposal["proposed_values"],
        "measurements": {"engine_temperature": 90},
    }


def execute(setup, **overrides):
    arguments = {
        "authorization_request": setup["authorization"],
        "proposal": setup["proposal"],
        "vehicle_info": setup["vehicle_info"],
        "heartbeat": setup["heartbeat"],
        "proposed_configuration": setup["configuration"],
        "post_calibration_measurements": setup["measurements"],
        "now": setup["now"],
    }
    arguments.update(overrides)
    return setup["workflow"].execute(**arguments)


def test_successful_calibration_completes(setup_workflow):
    setup = setup_workflow

    result = execute(setup)

    assert result["status"] == "COMPLETED"
    assert result["monitoring"]["status"] == "MONITORING_OK"
    assert result["configuration"] == setup["configuration"]


def test_unauthorized_user_is_rejected(setup_workflow):
    setup = setup_workflow
    request = dict(setup["authorization"])
    request["user_id"] = "unknown_user"

    result = execute(setup, authorization_request=request)

    assert result["status"] == "REJECTED_AUTHORIZATION"


def test_missing_heartbeat_blocks_calibration(setup_workflow):
    result = execute(setup_workflow, heartbeat=None)

    assert result["status"] == "REJECTED_COMMUNICATION"


def test_unsafe_proposal_is_rejected(setup_workflow):
    setup = setup_workflow
    proposal = dict(setup["proposal"])
    proposal["proposed_values"] = {
        "torque": 200.0,
        "fuel_pressure": 45.0,
    }

    result = execute(
        setup,
        proposal=proposal,
        proposed_configuration=proposal["proposed_values"],
    )

    assert result["status"] == "REJECTED_SAFETY"


def test_configuration_mismatch_is_rejected(setup_workflow):
    setup = setup_workflow

    result = execute(
        setup,
        proposed_configuration={"torque": 110.0},
    )

    assert result["status"] == "REJECTED_CONFIGURATION_MISMATCH"


def test_monitoring_failure_triggers_rollback(setup_workflow):
    setup = setup_workflow

    result = execute(
        setup,
        post_calibration_measurements={"engine_temperature": 130},
    )

    assert result["status"] == "ROLLED_BACK"
    assert result["recovery"]["status"] == "ROLLED_BACK"
    assert result["recovery"]["configuration"] == {
        "torque": 100.0,
        "fuel_pressure": 40.0,
    }
