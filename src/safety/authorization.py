"""Explicit authorization checks for calibration operations."""

from datetime import datetime, timezone
from typing import Any, Mapping


class AuthorizationManager:
    """Check whether a calibration request has explicit approval."""

    def authorize(
        self,
        request: Mapping[str, Any],
        approved_users: set[str],
    ) -> dict[str, Any]:
        if not isinstance(request, Mapping):
            request = {}

        user_id = request.get("user_id")
        approval = request.get("approved")
        operation = request.get("operation")

        valid_user = (
            isinstance(user_id, str)
            and bool(user_id.strip())
            and user_id in approved_users
        )

        valid_approval = approval is True
        valid_operation = operation == "CALIBRATION"

        reasons = []

        if not valid_user:
            reasons.append("User is not in the approved user list.")

        if not valid_approval:
            reasons.append("Explicit approval is missing.")

        if not valid_operation:
            reasons.append("Requested operation is not CALIBRATION.")

        authorized = not reasons

        return {
            "authorized": authorized,
            "decision": "APPROVED" if authorized else "REJECTED",
            "reasons": reasons,
            "audit": {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "user_id": user_id,
                "operation": operation,
            },
        }
