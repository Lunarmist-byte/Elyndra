"""Safe configuration snapshots and rollback handling."""

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Mapping


class RollbackManager:
    """Maintain a known safe configuration and restore it when needed."""

    def __init__(self, initial_configuration: Mapping[str, Any]) -> None:
        if not isinstance(initial_configuration, Mapping) or not initial_configuration:
            raise ValueError("Initial safe configuration must be a non-empty mapping.")

        self._safe_configuration = deepcopy(dict(initial_configuration))
        self._current_configuration = deepcopy(dict(initial_configuration))
        self._update_in_progress = False

    @property
    def current_configuration(self) -> dict[str, Any]:
        return deepcopy(self._current_configuration)

    @property
    def safe_configuration(self) -> dict[str, Any]:
        return deepcopy(self._safe_configuration)

    def begin_update(self, proposed_configuration: Mapping[str, Any]) -> dict[str, Any]:
        if self._update_in_progress:
            raise RuntimeError("Another configuration update is already in progress.")

        if not isinstance(proposed_configuration, Mapping) or not proposed_configuration:
            raise ValueError("Proposed configuration must be a non-empty mapping.")

        self._update_in_progress = True
        self._current_configuration = deepcopy(dict(proposed_configuration))

        return {
            "status": "UPDATE_STARTED",
            "configuration": self.current_configuration,
        }

    def complete_update(self, mark_as_safe: bool = False) -> dict[str, Any]:
        if not self._update_in_progress:
            raise RuntimeError("No configuration update is in progress.")

        if mark_as_safe:
            self._safe_configuration = deepcopy(self._current_configuration)

        self._update_in_progress = False

        return {
            "status": "UPDATE_COMPLETED",
            "configuration": self.current_configuration,
            "safe_configuration_updated": mark_as_safe,
        }

    def rollback(self, reason: str = "Update failed or interrupted") -> dict[str, Any]:
        self._current_configuration = deepcopy(self._safe_configuration)
        self._update_in_progress = False

        return {
            "status": "ROLLED_BACK",
            "reason": reason,
            "configuration": self.current_configuration,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        }

    def recover_after_interruption(self) -> dict[str, Any]:
        if self._update_in_progress:
            return self.rollback("Interrupted update detected.")

        return {
            "status": "NO_RECOVERY_REQUIRED",
            "configuration": self.current_configuration,
        }
