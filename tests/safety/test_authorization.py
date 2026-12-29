import pytest

from src.safety.authorization import AuthorizationManager


@pytest.fixture
def manager():
    return AuthorizationManager()


@pytest.fixture
def approved_users():
    return {"admin_001", "engineer_002"}


@pytest.fixture
def valid_request():
    return {
        "user_id": "admin_001",
        "approved": True,
        "operation": "CALIBRATION",
    }


def test_approved_user_is_authorized(manager, approved_users, valid_request):
    result = manager.authorize(valid_request, approved_users)

    assert result["authorized"] is True
    assert result["decision"] == "APPROVED"


def test_unapproved_user_is_rejected(manager, approved_users, valid_request):
    valid_request["user_id"] = "unknown_user"

    result = manager.authorize(valid_request, approved_users)

    assert result["authorized"] is False


def test_missing_approval_is_rejected(manager, approved_users, valid_request):
    valid_request["approved"] = False

    result = manager.authorize(valid_request, approved_users)

    assert result["decision"] == "REJECTED"


def test_non_calibration_operation_is_rejected(
    manager, approved_users, valid_request
):
    valid_request["operation"] = "DIAGNOSIS"

    result = manager.authorize(valid_request, approved_users)

    assert result["decision"] == "REJECTED"


def test_missing_user_is_rejected(manager, approved_users):
    result = manager.authorize({}, approved_users)

    assert result["authorized"] is False


def test_audit_information_is_returned(manager, approved_users, valid_request):
    result = manager.authorize(valid_request, approved_users)

    assert result["audit"]["user_id"] == "admin_001"
    assert result["audit"]["operation"] == "CALIBRATION"
    assert "timestamp_utc" in result["audit"]


def test_approval_must_be_explicit_boolean(
    manager, approved_users, valid_request
):
    valid_request["approved"] = "True"

    result = manager.authorize(valid_request, approved_users)

    assert result["authorized"] is False


def test_invalid_approved_user_list_fails_safely(manager, valid_request):
    result = manager.authorize(valid_request, set())

    assert result["decision"] == "REJECTED"
