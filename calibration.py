"""Member 3 core: versioned calibration package + change record.

Pure data model — no ECU, no protocol, no side effects. JSON-serializable for
audit and version tracking.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any


@dataclass
class Change:
    parameter: str
    adjustment_type: str  # shift | scale | target | offset | additive | reset
    old_value: float
    new_value: float
    unit: str
    rationale: str
    safety_ok: bool
    validation_criteria: list[str]
    confidence: float
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "Change":
        return Change(**d)


@dataclass
class Package:
    version: str
    timestamp: str
    ecu_id: str
    fault_category: str
    baseline_snapshot: dict[str, float] = field(default_factory=dict)
    changes: list[Change] = field(default_factory=list)
    status: str = "proposed"  # proposed | approved | rejected | applied | rolled_back
    safety_checks: list[str] = field(default_factory=list)
    authorizations: list[str] = field(default_factory=list)
    validation_result: dict[str, Any] | None = None
    rollback_target: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "timestamp": self.timestamp,
            "ecu_id": self.ecu_id,
            "fault_category": self.fault_category,
            "baseline_snapshot": self.baseline_snapshot,
            "changes": [c.to_dict() for c in self.changes],
            "status": self.status,
            "safety_checks": list(self.safety_checks),
            "authorizations": list(self.authorizations),
            "validation_result": self.validation_result,
            "rollback_target": self.rollback_target,
        }

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "Package":
        return Package(
            version=d["version"],
            timestamp=d["timestamp"],
            ecu_id=d["ecu_id"],
            fault_category=d["fault_category"],
            baseline_snapshot=d.get("baseline_snapshot", {}),
            changes=[Change.from_dict(c) for c in d.get("changes", [])],
            status=d.get("status", "proposed"),
            safety_checks=d.get("safety_checks", []),
            authorizations=d.get("authorizations", []),
            validation_result=d.get("validation_result"),
            rollback_target=d.get("rollback_target"),
        )

    def save_json(self, path: str) -> None:
        import json
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @staticmethod
    def load_json(path: str) -> "Package":
        import json
        with open(path) as f:
            return Package.from_dict(json.load(f))

    def snapshot(self, current_values: dict[str, float]) -> None:
        self.baseline_snapshot = dict(current_values)
        self.rollback_target = self.version

    def approve(self, authorized_by: str, checks: list[str]) -> None:
        if self.status != "proposed":
            raise ValueError(f"Cannot approve package in status '{self.status}'")
        self.status = "approved"
        self.authorizations.append(f"{now_iso()}: {authorized_by}")
        self.safety_checks.extend(checks)

    def reject(self, reason: str) -> None:
        self.status = "rejected"
        self.safety_checks.append(f"REJECTED: {reason}")

    def mark_applied(self) -> None:
        self.status = "applied"

    def mark_rolled_back(self) -> None:
        self.status = "rolled_back"


def new_version(previous: str | None = None) -> str:
    if not previous:
        return "1.0.0"
    parts = str(previous).split(".")
    parts[-1] = str(int(parts[-1]) + 1)
    return ".".join(parts)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
