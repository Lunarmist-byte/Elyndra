import pytest

from src.safety.rollback_manager import RollbackManager


@pytest.fixture
def initial_configuration():
    return {
        "torque_limit": 50.0,
        "fuel_limit": 10.0,
    }


@pytest.fixture
def manager(initial_configuration):
    return RollbackManager(initial_configuration)


def test_initial_configuration_is_safe(manager, initial_configuration):
    assert manager.current_configuration == initial_configuration
    assert manager.safe_configuration == initial_configuration


def test_begin_update_changes_current_configuration(manager):
    proposed = {"torque_limit": 55.0, "fuel_limit": 11.0}

    result = manager.begin_update(proposed)

    assert result["status"] == "UPDATE_STARTED"
    assert manager.current_configuration == proposed


def test_complete_update_preserves_safe_configuration(manager):
    proposed = {"torque_limit": 55.0, "fuel_limit": 11.0}
    manager.begin_update(proposed)

    result = manager.complete_update(mark_as_safe=True)

    assert result["status"] == "UPDATE_COMPLETED"
    assert manager.safe_configuration == proposed


def test_rollback_restores_previous_safe_configuration(manager):
    safe = manager.safe_configuration
    manager.begin_update({"torque_limit": 90.0, "fuel_limit": 18.0})

    result = manager.rollback("Safety check failed.")

    assert result["status"] == "ROLLED_BACK"
    assert manager.current_configuration == safe


def test_interrupted_update_triggers_recovery(manager):
    safe = manager.safe_configuration
    manager.begin_update({"torque_limit": 90.0, "fuel_limit": 18.0})

    result = manager.recover_after_interruption()

    assert result["status"] == "ROLLED_BACK"
    assert manager.current_configuration == safe


def test_no_interruption_requires_no_recovery(manager):
    result = manager.recover_after_interruption()

    assert result["status"] == "NO_RECOVERY_REQUIRED"


def test_second_update_is_blocked_while_one_is_active(manager):
    manager.begin_update({"torque_limit": 55.0, "fuel_limit": 11.0})

    with pytest.raises(RuntimeError):
        manager.begin_update({"torque_limit": 60.0, "fuel_limit": 12.0})


def test_completion_without_update_is_rejected(manager):
    with pytest.raises(RuntimeError):
        manager.complete_update()


def test_empty_initial_configuration_is_rejected():
    with pytest.raises(ValueError):
        RollbackManager({})


def test_configuration_snapshot_is_protected(manager):
    snapshot = manager.current_configuration
    snapshot["torque_limit"] = 999.0

    assert manager.current_configuration["torque_limit"] == 50.0


def test_update_does_not_modify_original_safe_configuration(manager):
    manager.begin_update({"torque_limit": 65.0, "fuel_limit": 12.0})
    manager.complete_update(mark_as_safe=False)

    assert manager.safe_configuration == {
        "torque_limit": 50.0,
        "fuel_limit": 10.0,
    }
