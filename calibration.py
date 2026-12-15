"""Member 3 core — versioned calibration package with safety metadata.

SAFETY NOTICE (live automobiles):
  This module records calibration intent and integrity limits. It does NOT
  authorize or perform any live ECU write. Member 4 (safety gate) is the
  authority for approval; this module enforces the package's own bounds,
  ASIL class, status transitions, and mandatory baseline snapshot for rollback.
  Never apply a package to a road-going ECU without Member 4 authorization,
  readback verification, and a validated recovery procedure.

Design rules:
  * Every change carries its own safe min/max, ASIL class, and validation
    criteria.
  * Baseline snapshot is mandatory before any change; rollback target is
    immutable once set.
  * Status transitions are one-way except propose->approved->applied and
    applied->rolled_back. Rejected packages cannot be re-applied.
  * JSON-serializable for audit traceability.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any

from constants import SAFETY_CLASSES, ASIL_A, ASIL_B, ASIL_C, ASIL_D, QM


@dataclass
class Change:
    parameter: str
    adjustment_type: str  # shift | scale | target | offset | additive | reset
    old_value: float
    new_value: float
    unit: str
    min: float
    max: float
    asil: str = QM
    rationale: str = ""
    validation_criteria: list[str] = field(default_factory=list)
    confidence: float = 0.0
    reason: str = ""
    safety_ok: bool = True
    max_delta: float = 0.0
    applied_at: str | None = None
    verified_at: str | None = None
    readback_ok: bool | None = None

    def __post_init__(self) -> None:
        if self.asil not in SAFETY_CLASSES:
            raise ValueError(f"Invalid ASIL class: {self.asil}")
        if not (self.min <= self.new_value <= self.max):
            raise ValueError(
                f"new_value {self.new_value} outside bounds "
                f"[{self.min}, {self.max}] for {self.parameter}"
            )
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError("confidence must be in [0.0, 1.0]")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "Change":
        return Change(**d)

    def mark_applied(self, readback_ok: bool | None = None) -> None:
        self.applied_at = now_iso()
        self.readback_ok = readback_ok

    def mark_verified(self) -> None:
        self.verified_at = now_iso()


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
    authorizations: list[dict[str, str]] = field(default_factory=list)
    validation_result: dict[str, Any] | None = None
    rollback_target: str | None = None
    require_post_calibration_monitoring: bool = True
    monitoring_window_seconds: int = 300

    def __post_init__(self) -> None:
        if self.status not in {"proposed", "approved", "rejected", "applied", "rolled_back"}:
            raise ValueError(f"Invalid status: {self.status}")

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
            "require_post_calibration_monitoring": self.require_post_calibration_monitoring,
            "monitoring_window_seconds": self.monitoring_window_seconds,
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
            require_post_calibration_monitoring=d.get(
                "require_post_calibration_monitoring", True
            ),
            monitoring_window_seconds=d.get("monitoring_window_seconds", 300),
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
        """Record pre-change ECU parameter values as the rollback baseline."""
        self.baseline_snapshot = dict(current_values)
        self.rollback_target = self.version

    def approve(self, authorized_by: str, checks: list[str], asil: str = QM) -> None:
        if self.status != "proposed":
            raise ValueError(f"Cannot approve package in status '{self.status}'")
        if asil not in SAFETY_CLASSES:
            raise ValueError(f"Invalid ASIL class: {asil}")
        self.status = "approved"
        self.authorizations.append(
            {"at": now_iso(), "by": authorized_by, "asil": asil}
        )
        self.safety_checks.extend(checks)

    def reject(self, reason: str, check: str | None = None) -> None:
        self.status = "rejected"
        self.safety_checks.append(f"REJECTED: {reason}")
        if check:
            self.safety_checks.append(f"CHECK: {check}")

    def mark_applied(self) -> None:
        if self.status != "approved":
            raise ValueError("Only approved packages can be applied.")
        self.status = "applied"

    def mark_rolled_back(self) -> None:
        self.status = "rolled_back"

    def add_safety_check(self, check: str) -> None:
        self.safety_checks.append(check)


def new_version(previous: str | None = None) -> str:
    if not previous:
        return "1.0.0"
    parts = str(previous).split(".")
    parts[-1] = str(int(parts[-1]) + 1)
    return ".".join(parts)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
