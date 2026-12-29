from datetime import datetime, timedelta, timezone

import pytest

from src.safety.communication_guard import CommunicationGuard


@pytest.fixture
def guard():
    return CommunicationGuard(max_age_seconds=2.0)


def test_recent_heartbeat_allows_update(guard):
    now = datetime.now(timezone.utc)

    result = guard.check(now, now)

    assert result["status"] == "COMMUNICATION_OK"
    assert result["allow_update"] is True


def test_missing_heartbeat_blocks_update(guard):
    result = guard.check(None)

    assert result["status"] == "COMMUNICATION_LOST"
    assert result["allow_update"] is False


def test_stale_heartbeat_blocks_update(guard):
    now = datetime.now(timezone.utc)
    heartbeat = now - timedelta(seconds=5)

    result = guard.check(heartbeat, now)

    assert result["status"] == "COMMUNICATION_LOST"
    assert result["allow_update"] is False


def test_heartbeat_at_limit_allows_update(guard):
    now = datetime.now(timezone.utc)
    heartbeat = now - timedelta(seconds=2)

    result = guard.check(heartbeat, now)

    assert result["status"] == "COMMUNICATION_OK"


def test_future_heartbeat_is_rejected(guard):
    now = datetime.now(timezone.utc)
    heartbeat = now + timedelta(seconds=5)

    result = guard.check(heartbeat, now)

    assert result["status"] == "COMMUNICATION_INVALID"
    assert result["allow_update"] is False


def test_timezone_naive_heartbeat_is_rejected(guard):
    heartbeat = datetime.now()

    result = guard.check(heartbeat, datetime.now(timezone.utc))

    assert result["status"] == "COMMUNICATION_INVALID"
    assert result["allow_update"] is False


def test_invalid_maximum_age_is_rejected():
    with pytest.raises(ValueError):
        CommunicationGuard(max_age_seconds=0)

    with pytest.raises(ValueError):
        CommunicationGuard(max_age_seconds=-1)


def test_boolean_maximum_age_is_rejected():
    with pytest.raises(ValueError):
        CommunicationGuard(max_age_seconds=True)


def test_heartbeat_age_is_reported(guard):
    now = datetime.now(timezone.utc)
    heartbeat = now - timedelta(seconds=1)

    result = guard.check(heartbeat, now)

    assert result["heartbeat_age_seconds"] == pytest.approx(1.0)
