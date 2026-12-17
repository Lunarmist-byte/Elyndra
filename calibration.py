"""Member 3 - Calibration data model.

Versioned calibration package with safety metadata, ASIL classification,
mandatory baseline snapshot, and immutable rollback target.

SAFETY NOTICE: This module records calibration intent and integrity limits.
It does NOT authorize or perform any live ECU write.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, model_validator

from exceptions import CalibrationError, SafetyError

SAFETY_CLASSES = {"QM", "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D"}
VALID_STATUSES = {"proposed", "approved", "rejected", "applied", "rolled_back"}
VALID_ADJUSTMENT_TYPES = {
    "shift", "scale", "target", "offset", "additive", "reset",
}


class Change(BaseModel):
    """A single calibration adjustment with safety metadata."""

    parameter: str = Field(..., min_length=1, description="Calibration parameter name")
    adjustment_type: str = Field(
        ..., description="shift | scale | target | offset | additive | reset"
    )
    old_value: float = Field(..., description="Baseline value before change")
    new_value: float = Field(..., description="Proposed new value")
    unit: str = Field(default="", description="Physical unit")
    min: float = Field(..., description="Safe minimum bound")
    max: float = Field(..., description="Safe maximum bound")
    asil: str = Field(default="QM", description="ISO 26262 safety class")
    rationale: str = Field(default="", description="Why this change is proposed")
    validation_criteria: list[str] = Field(
        default_factory=list, description="Criteria to validate after apply"
    )
    confidence: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Confidence in this change"
    )
    safety_ok: bool = Field(default=True, description="Passed safety bounds check")
    max_delta: float = Field(
        default=0.0, description="Maximum per-step delta (rate limit)"
    )
    applied_at: str | None = Field(default=None, description="ISO timestamp when applied")
    verified_at: str | None = Field(
        default=None, description="ISO timestamp when verified"
    )
    readback_ok: bool | None = Field(
        default=None, description="Readback verification result"
    )

    @field_validator("adjustment_type")
    @classmethod
    def _validate_adjustment_type(cls, v: str) -> str:
        if v not in VALID_ADJUSTMENT_TYPES:
            raise CalibrationError(
                f"Invalid adjustment_type '{v}'. Must be one of {VALID_ADJUSTMENT_TYPES}"
            )
        return v

    @field_validator("asil")
    @classmethod
    def _validate_asil(cls, v: str) -> str:
        if v not in SAFETY_CLASSES:
            raise CalibrationError(f"Invalid ASIL class '{v}'. Must be one of {SAFETY_CLASSES}")
        return v

    @field_validator("max")
    @classmethod
    def _validate_bounds(cls, v: float, info: Any) -> float:
        if "min" in info.data and v < info.data["min"]:
            raise CalibrationError(f"max ({v}) must be >= min ({info.data['min']})")
        return v

    @model_validator(mode="after")
    def _validate_new_value_in_bounds(self) -> "Change":
        if not (self.min <= self.new_value <= self.max):
            raise CalibrationError(
                f"new_value {self.new_value} outside bounds [{self.min}, {self.max}] "
                f"for {self.parameter}"
            )
        return self

    @property
    def is_valid(self) -> bool:
        if self.min > self.max:
            return False
        if self.new_value < self.min or self.new_value > self.max:
            return False
        if self.confidence < 0.0 or self.confidence > 1.0:
            return False
        return True

    @property
    def is_proposed(self) -> bool:
        return self.status == "proposed" if hasattr(self, "status") else False

    def mark_applied(self, readback_ok: bool | None = None) -> None:
        self.applied_at = _now_iso()
        self.readback_ok = readback_ok

    def mark_verified(self) -> None:
        self.verified_at = _now_iso()


class Package(BaseModel):
    """Versioned, auditable calibration package.

    Status lifecycle is one-way except:
      proposed -> approved -> applied -> rolled_back
    Rejected packages cannot be re-applied.
    """

    version: str = Field(..., min_length=1, description="Semantic version string")
    timestamp: str = Field(..., description="ISO 8601 creation timestamp")
    ecu_id: str = Field(..., min_length=1, description="Target ECU identifier")
    fault_category: str = Field(..., description="Diagnosed fault category")
    baseline_snapshot: dict[str, float] = Field(
        default_factory=dict, description="Pre-change ECU parameter values (rollback baseline)"
    )
    changes: list[Change] = Field(default_factory=list, description="Calibration changes")
    status: str = Field(default="proposed", description="Package lifecycle status")
    safety_checks: list[str] = Field(default_factory=list, description="Safety check results")
    authorizations: list[dict[str, str]] = Field(
        default_factory=list, description="Authorization records"
    )
    validation_result: dict[str, Any] | None = Field(
        default=None, description="Offline simulation result"
    )
    rollback_target: str | None = Field(
        default=None, description="Version to roll back to (immutable once set)"
    )
    require_post_calibration_monitoring: bool = Field(
        default=True, description="Whether post-calibration monitoring is required"
    )
    monitoring_window_seconds: int = Field(
        default=300, ge=0, description="Post-calibration monitoring window in seconds"
    )
    id: str = Field(default_factory=lambda: str(uuid4()), description="Unique package ID")

    @field_validator("status")
    @classmethod
    def _validate_status(cls, v: str) -> str:
        if v not in VALID_STATUSES:
            raise CalibrationError(f"Invalid status '{v}'. Must be one of {VALID_STATUSES}")
        return v

    # Status helper methods
    @property
    def is_proposed(self) -> bool:
        return self.status == "proposed"

    @property
    def is_approved(self) -> bool:
        return self.status == "approved"

    @property
    def is_applied(self) -> bool:
        return self.status == "applied"

    @property
    def is_rejected(self) -> bool:
        return self.status == "rejected"

    @property
    def is_rolled_back(self) -> bool:
        return self.status == "rolled_back"

    def snapshot(self, current_values: dict[str, float]) -> None:
        """Record pre-change ECU parameter values as the rollback baseline."""
        self.baseline_snapshot = dict(current_values)
        self.rollback_target = self.version

    def approve(self, authorized_by: str, checks: list[str], asil: str = "QM") -> None:
        if self.status != "proposed":
            raise SafetyError(f"Cannot approve package in status '{self.status}'")
        if asil not in SAFETY_CLASSES:
            raise CalibrationError(f"Invalid ASIL class: {asil}")
        self.status = "approved"
        self.authorizations.append(
            {"at": _now_iso(), "by": authorized_by, "asil": asil}
        )
        self.safety_checks.extend(checks)

    def reject(self, reason: str, check: str | None = None) -> None:
        self.status = "rejected"
        self.safety_checks.append(f"REJECTED: {reason}")
        if check:
            self.safety_checks.append(f"CHECK: {check}")

    def mark_applied(self) -> None:
        if self.status != "approved":
            raise SafetyError("Only approved packages can be applied.")
        self.status = "applied"

    def mark_rolled_back(self) -> None:
        self.status = "rolled_back"

    def add_safety_check(self, check: str) -> None:
        self.safety_checks.append(check)

    def to_json(self) -> str:
        import json
        return json.dumps(self.model_dump(), indent=2)

    @classmethod
    def from_json(cls, data: str) -> "Package":
        import json
        return cls.model_validate(json.loads(data))


def new_version(previous: str | None = None) -> str:
    """Increment the patch segment of a semantic version."""
    if not previous:
        return "1.0.0"
    parts = str(previous).split(".")
    parts[-1] = str(int(parts[-1]) + 1)
    return ".".join(parts)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
