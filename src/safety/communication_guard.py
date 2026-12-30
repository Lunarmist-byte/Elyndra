"""Communication health checks for calibration operations."""

from datetime import datetime, timezone
from typing import Any


class CommunicationGuard:
    """Detect missing or stale communication heartbeats."""

    def __init__(self, max_age_seconds: float = 2.0) -> None:
        if (
            isinstance(max_age_seconds, bool)
            or not isinstance(max_age_seconds, (int, float))
            or max_age_seconds <= 0
        ):
            raise ValueError("Maximum heartbeat age must be positive.")

        self.max_age_seconds = float(max_age_seconds)

    def check(
        self,
        last_heartbeat: datetime | None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """Return communication status using timezone-aware timestamps."""

        if last_heartbeat is None:
            return {
                "status": "COMMUNICATION_LOST",
                "allow_update": False,
                "reason": "No communication heartbeat received.",
            }

        now = now or datetime.now(timezone.utc)

        if (
            not isinstance(last_heartbeat, datetime)
            or not isinstance(now, datetime)
            or last_heartbeat.tzinfo is None
            or now.tzinfo is None
        ):
            return {
                "status": "COMMUNICATION_INVALID",
                "allow_update": False,
                "reason": "Heartbeat timestamps must be timezone-aware datetimes.",
            }

        age = (now - last_heartbeat).total_seconds()

        if age < 0:
            return {
                "status": "COMMUNICATION_INVALID",
                "allow_update": False,
                "reason": "Heartbeat timestamp is in the future.",
            }

        if age > self.max_age_seconds:
            return {
                "status": "COMMUNICATION_LOST",
                "allow_update": False,
                "heartbeat_age_seconds": age,
                "reason": "Heartbeat is older than the permitted limit.",
            }

        return {
            "status": "COMMUNICATION_OK",
            "allow_update": True,
            "heartbeat_age_seconds": age,
            "reason": "Communication heartbeat is recent.",
        }
