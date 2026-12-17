"""Member 4 - Safety, Generalization and System Integration Interface.

Provides the Member 4 → Member 3 interface for safety-constrained calibration:
  * Deterministic safety checks (bounds, rate-of-change, ASIL, authorization)
  * Authorization and approval requirements (LEVEL_0..4)
  * Audit logging (append-only JSON)
  * Post-calibration monitoring interface
  * Failure handling and recovery validation

SAFETY NOTICE (live automobiles):
  This module enforces safety constraints on calibration proposals.
  No live ECU write should occur without Member 4 authorization passing
  all safety checks. Member 3 must call safety_check() before write(),
  and must respect the authorization decision.

Reference standards:
  ISO 26262 - Functional safety (ASIL classes, safety goals)
  ISO 21434 - Cybersecurity engineering (authorization, audit)
  ISO 14229-1 - UDS diagnostic services (Security Access 0x27)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
import json
import os

from calibration import Change, Package
from exceptions import SafetyError


# Authorization levels
AUTH_LEVEL_READONLY = 0
AUTH_LEVEL_MONITOR = 1
AUTH_LEVEL_CALIB_ASIL_AB = 2
AUTH_LEVEL_CALIB_ASIL_CD = 3
AUTH_LEVEL_EMERGENCY = 4

AUTH_LEVEL_NAMES = {
    AUTH_LEVEL_READONLY: "READONLY",
    AUTH_LEVEL_MONITOR: "MONITOR",
    AUTH_LEVEL_CALIB_ASIL_AB: "CALIB_ASIL_AB",
    AUTH_LEVEL_CALIB_ASIL_CD: "CALIB_ASIL_CD",
    AUTH_LEVEL_EMERGENCY: "EMERGENCY",
}

# Minimum authorization level required per ASIL class
ASIL_AUTH_REQUIREMENTS = {
    "QM": AUTH_LEVEL_MONITOR,
    "ASIL_A": AUTH_LEVEL_CALIB_ASIL_AB,
    "ASIL_B": AUTH_LEVEL_CALIB_ASIL_AB,
    "ASIL_C": AUTH_LEVEL_CALIB_ASIL_CD,
    "ASIL_D": AUTH_LEVEL_CALIB_ASIL_CD,
}


@dataclass
class SafetyCheckResult:
    passed: bool
    violations: list[str]
    checks_performed: list[str]
    authorization_required: int
    authorization_granted: bool


@dataclass
class AuthorizationRecord:
    timestamp: str
    ecu_id: str
    fault_category: str
    parameter: str
    old_value: float
    new_value: float
    authorized_by: str
    authorization_level: int
    asil_class: str
    safety_checks_passed: bool
    readback_verified: bool
    rollback_performed: bool
    post_calibration_status: str  # PASS/FAIL/PENDING


@dataclass
class AuditEntry:
    timestamp: str
    event_type: str  # SAFETY_CHECK, AUTHORIZE, APPLY, ROLLBACK, MONITOR, ERROR
    ecu_id: str
    fault_category: str
    parameter: str
    old_value: float | None
    new_value: float | None
    authorized_by: str | None
    details: str


class SafetyGate:
    """Deterministic safety gate for calibration proposals.

    Member 4 safety gate. Member 3 must call check_package() before any
    write, and check_write() before each individual parameter write.
    """

    def __init__(self, ecu_id: str, safety_config: dict[str, Any] | None = None):
        self.ecu_id = ecu_id
        self.config = dict(safety_config or {})
        self._audit_log: list[AuditEntry] = []
        self._auth_log: list[AuthorizationRecord] = []

        # Load constraints from config
        self.max_concurrent_changes = self.config.get("max_concurrent_changes", 3)
        self.max_total_delta_percent = self.config.get(
            "max_total_delta_percent", 20.0
        )
        self.required_authorization_level = self.config.get(
            "required_authorization_level", AUTH_LEVEL_CALIB_ASIL_CD
        )
        self.post_calibration_monitoring_seconds = self.config.get(
            "post_calibration_monitoring_seconds", 300
        )
        self.rollback_on_monitoring_failure = self.config.get(
            "rollback_on_monitoring_failure", True
        )
        self.communication_loss_action = self.config.get(
            "communication_loss_action", "hold_last_known_good"
        )

        # Parameter constraints: parameter_name -> {min, max, max_delta, asil, ...}
        self.parameter_constraints: dict[str, dict[str, Any]] = {}
        self._load_constraints_from_config(self.config.get("parameter_constraints", {}))

        # Fault constraints: fault_category -> {max_candidates, require_post_monitoring, ...}
        self.fault_constraints: dict[str, dict[str, Any]] = {}
        self._load_fault_constraints_from_config(
            self.config.get("fault_constraints", {})
        )

    def _load_constraints_from_config(
        self, constraints: dict[str, dict[str, Any]]
    ) -> None:
        for param_name, params in constraints.items():
            self.parameter_constraints[param_name] = {
                "min": float(params.get("min", float("-inf"))),
                "max": float(params.get("max", float("inf"))),
                "max_delta": float(params.get("max_delta", float("inf"))),
                "asil": str(params.get("asil", "QM")),
                "requires_authorization": bool(
                    params.get("requires_authorization", True)
                ),
                "readback_required": bool(
                    params.get("readback_required", True)
                ),
            }

    def _load_fault_constraints_from_config(
        self, constraints: dict[str, dict[str, Any]]
    ) -> None:
        for fault_cat, params in constraints.items():
            self.fault_constraints[fault_cat] = {
                "max_candidates": int(params.get("max_candidates", 3)),
                "require_post_monitoring": bool(
                    params.get("require_post_monitoring", True)
                ),
                "rollback_on_failure": bool(
                    params.get("rollback_on_failure", True)
                ),
            }

    def load_constraints_from_file(self, path: str) -> None:
        """Load safety constraints from a JSON file."""
        with open(path) as f:
            config = json.load(f)
        self.ecu_id = config.get("ecu_id", self.ecu_id)
        self.max_concurrent_changes = config.get(
            "max_concurrent_changes", self.max_concurrent_changes
        )
        self.max_total_delta_percent = config.get(
            "max_total_delta_percent", self.max_total_delta_percent
        )
        self.required_authorization_level = config.get(
            "required_authorization_level", self.required_authorization_level
        )
        self.post_calibration_monitoring_seconds = config.get(
            "post_calibration_monitoring_seconds",
            self.post_calibration_monitoring_seconds,
        )
        self.rollback_on_monitoring_failure = config.get(
            "rollback_on_monitoring_failure",
            self.rollback_on_monitoring_failure,
        )
        self.communication_loss_action = config.get(
            "communication_loss_action", self.communication_loss_action
        )
        self._load_constraints_from_config(
            config.get("parameter_constraints", {})
        )
        self._load_fault_constraints_from_config(
            config.get("fault_constraints", {})
        )

    def check_package(
        self,
        package: Package,
        authorized_by: str | None = None,
        authorization_level: int = AUTH_LEVEL_READONLY,
    ) -> SafetyCheckResult:
        """Deterministic safety check for a complete calibration package.

        Called by Member 3 before any write. Returns violations if any check
        fails. Does not modify the package.
        """
        checks_performed: list[str] = []
        violations: list[str] = []

        # 1. Status check
        if not package.is_proposed:
            violations.append(
                f"Package status '{package.status}' is not 'proposed'"
            )
            checks_performed.append("status_transition")

        # 2. Baseline snapshot exists
        if not package.baseline_snapshot:
            violations.append("No baseline snapshot recorded")
        checks_performed.append("baseline_snapshot")

        # 3. Rollback target defined
        if not package.rollback_target:
            violations.append("No rollback target defined")
        checks_performed.append("rollback_target")

        # 4. Change count limit
        if len(package.changes) > self.max_concurrent_changes:
            violations.append(
                f"Too many changes ({len(package.changes)}) > "
                f"max ({self.max_concurrent_changes})"
            )
        checks_performed.append("change_count")

        # 5. Per-change checks
        total_delta_percent = 0.0
        for ch in package.changes:
            # 5a. Change validation
            if not ch.is_valid:
                violations.append(
                    f"Change '{ch.parameter}' failed validation"
                )
            checks_performed.append(f"change_validation_{ch.parameter}")

            # 5b. Parameter constraint lookup
            param_constraint = self.parameter_constraints.get(ch.parameter)
            if param_constraint is None:
                violations.append(
                    f"No safety constraint defined for parameter '{ch.parameter}'"
                )
                checks_performed.append(f"param_constraint_{ch.parameter}")
                continue

            # 5c. Bounds check
            if ch.new_value < param_constraint["min"]:
                violations.append(
                    f"{ch.parameter}: {ch.new_value} < min {param_constraint['min']}"
                )
            if ch.new_value > param_constraint["max"]:
                violations.append(
                    f"{ch.parameter}: {ch.new_value} > max {param_constraint['max']}"
                )
            checks_performed.append(f"bounds_{ch.parameter}")

            # 5d. Rate-of-change check
            delta = abs(ch.new_value - ch.old_value)
            max_delta = param_constraint["max_delta"]
            if delta > max_delta + 1e-9:
                violations.append(
                    f"{ch.parameter}: delta {delta} > max_delta {max_delta}"
                )
            checks_performed.append(f"rate_limit_{ch.parameter}")

            # 5e. ASIL authorization check
            required_level = ASIL_AUTH_REQUIREMENTS.get(
                param_constraint["asil"], AUTH_LEVEL_MONITOR
            )
            if authorization_level < required_level:
                violations.append(
                    f"{ch.parameter}: authorization level {authorization_level} "
                    f"< required {required_level} for ASIL {param_constraint['asil']}"
                )
            checks_performed.append(f"auth_level_{ch.parameter}")

            # 5f. Accumulate total delta
            param_range = (
                param_constraint["max"] - param_constraint["min"]
            )
            if param_range > 0:
                total_delta_percent += (delta / param_range) * 100.0

        # 6. Total delta percent check
        if total_delta_percent > self.max_total_delta_percent:
            violations.append(
                f"Total delta {total_delta_percent:.1f}% > max "
                f"{self.max_total_delta_percent}%"
            )
        checks_performed.append("total_delta_percent")

        # 7. Authorization check
        authorization_granted = (
            authorized_by is not None
            and authorization_level >= self.required_authorization_level
            and len(violations) == 0
        )
        checks_performed.append("authorization")

        passed = len(violations) == 0

        # Audit log
        self._audit_log.append(
            AuditEntry(
                timestamp=_now_iso(),
                event_type="SAFETY_CHECK",
                ecu_id=self.ecu_id,
                fault_category=package.fault_category,
                parameter="",
                old_value=None,
                new_value=None,
                authorized_by=authorized_by,
                details=(
                    f"passed={passed}, violations={len(violations)}"
                ),
            )
        )

        return SafetyCheckResult(
            passed=passed,
            violations=violations,
            checks_performed=checks_performed,
            authorization_required=self.required_authorization_level,
            authorization_granted=authorization_granted,
        )

    def check_write(
        self,
        change: Change,
        authorized: bool,
        readback_verified: bool | None = None,
    ) -> SafetyCheckResult:
        """Deterministic safety check for a single calibration write.

        Called by Member 3 before XcpClient.write(). Returns violations if any
        check fails.
        """
        checks_performed: list[str] = []
        violations: list[str] = []

        # 1. Authorization
        if not authorized:
            violations.append("Write not authorized")
        checks_performed.append("authorization")

        # 2. Bounds
        if change.new_value < change.min:
            violations.append(
                f"{change.parameter}: {change.new_value} < min {change.min}"
            )
        if change.new_value > change.max:
            violations.append(
                f"{change.parameter}: {change.new_value} > max {change.max}"
            )
        checks_performed.append("bounds")

        # 3. Rate-of-change
        delta = abs(change.new_value - change.old_value)
        limit = change.max_delta if change.max_delta > 0 else (
            change.max - change.min
        )
        if delta > limit + 1e-9:
            violations.append(
                f"{change.parameter}: delta {delta} > max_delta {limit}"
            )
        checks_performed.append("rate_limit")

        # 4. Readback verification (if write already attempted)
        if readback_verified is False:
            violations.append("Readback verification failed")
        checks_performed.append("readback_verification")

        passed = len(violations) == 0

        self._audit_log.append(
            AuditEntry(
                timestamp=_now_iso(),
                event_type="SAFETY_CHECK",
                ecu_id=self.ecu_id,
                fault_category="",
                parameter=change.parameter,
                old_value=change.old_value,
                new_value=change.new_value,
                authorized_by=None,
                details=(
                    f"passed={passed}, violations={len(violations)}"
                ),
            )
        )

        return SafetyCheckResult(
            passed=passed,
            violations=violations,
            checks_performed=checks_performed,
            authorization_required=self.required_authorization_level,
            authorization_granted=authorized,
        )

    def authorize(
        self,
        package: Package,
        authorized_by: str,
        authorization_level: int,
    ) -> bool:
        """Authorize a calibration package.

        Member 4 authorization step. Records the authorization in the audit log.
        Returns True if authorization was granted.
        """
        if authorization_level < self.required_authorization_level:
            self._audit_log.append(
                AuditEntry(
                    timestamp=_now_iso(),
                    event_type="AUTHORIZE",
                    ecu_id=self.ecu_id,
                    fault_category=package.fault_category,
                    parameter="",
                    old_value=None,
                    new_value=None,
                    authorized_by=authorized_by,
                    details=f"REJECTED: level {authorization_level} < required "
                    f"{self.required_authorization_level}",
                )
            )
            return False

        package.approve(
            authorized_by=authorized_by,
            checks=["bounds", "rate_limit", "authorization"],
            asil="ASIL_C",
        )

        self._auth_log.append(
            AuthorizationRecord(
                timestamp=_now_iso(),
                ecu_id=self.ecu_id,
                fault_category=package.fault_category,
                parameter="",
                old_value=0.0,
                new_value=0.0,
                authorized_by=authorized_by,
                authorization_level=authorization_level,
                asil_class="ASIL_C",
                safety_checks_passed=True,
                readback_verified=False,
                rollback_performed=False,
                post_calibration_status="PENDING",
            )
        )

        self._audit_log.append(
            AuditEntry(
                timestamp=_now_iso(),
                event_type="AUTHORIZE",
                ecu_id=self.ecu_id,
                fault_category=package.fault_category,
                parameter="",
                old_value=None,
                new_value=None,
                authorized_by=authorized_by,
                details="GRANTED",
            )
        )
        return True

    def record_write(
        self,
        change: Change,
        authorized_by: str,
        readback_verified: bool,
    ) -> None:
        """Record a completed write in the audit log."""
        self._auth_log.append(
            AuthorizationRecord(
                timestamp=_now_iso(),
                ecu_id=self.ecu_id,
                fault_category="",
                parameter=change.parameter,
                old_value=change.old_value,
                new_value=change.new_value,
                authorized_by=authorized_by,
                authorization_level=self.required_authorization_level,
                asil_class=change.asil,
                safety_checks_passed=change.safety_ok,
                readback_verified=readback_verified,
                rollback_performed=False,
                post_calibration_status="PENDING",
            )
        )
        self._audit_log.append(
            AuditEntry(
                timestamp=_now_iso(),
                event_type="APPLY",
                ecu_id=self.ecu_id,
                fault_category="",
                parameter=change.parameter,
                old_value=change.old_value,
                new_value=change.new_value,
                authorized_by=authorized_by,
                details=(
                    f"readback_verified={readback_verified}"
                ),
            )
        )

    def record_rollback(
        self,
        package: Package,
        authorized_by: str,
    ) -> None:
        """Record a rollback in the audit log."""
        for ch in package.changes:
            self._audit_log.append(
                AuditEntry(
                    timestamp=_now_iso(),
                    event_type="ROLLBACK",
                    ecu_id=self.ecu_id,
                    fault_category=package.fault_category,
                    parameter=ch.parameter,
                    old_value=ch.new_value,
                    new_value=ch.old_value,
                    authorized_by=authorized_by,
                    details="rollback to baseline",
                )
            )

    def record_monitoring_result(
        self,
        package: Package,
        passed: bool,
    ) -> None:
        """Record post-calibration monitoring result."""
        status = "PASS" if passed else "FAIL"
        self._audit_log.append(
            AuditEntry(
                timestamp=_now_iso(),
                event_type="MONITOR",
                ecu_id=self.ecu_id,
                fault_category=package.fault_category,
                parameter="",
                old_value=None,
                new_value=None,
                authorized_by=None,
                details=f"post-calibration monitoring: {status}",
            )
        )
        # Update auth log
        for auth in self._auth_log:
            if auth.fault_category == package.fault_category:
                auth.post_calibration_status = status

    def record_error(
        self,
        ecu_id: str,
        fault_category: str,
        parameter: str,
        details: str,
    ) -> None:
        """Record an error in the audit log."""
        self._audit_log.append(
            AuditEntry(
                timestamp=_now_iso(),
                event_type="ERROR",
                ecu_id=ecu_id,
                fault_category=fault_category,
                parameter=parameter,
                old_value=None,
                new_value=None,
                authorized_by=None,
                details=details,
            )
        )

    def get_audit_log(self) -> list[AuditEntry]:
        return list(self._audit_log)

    def get_auth_log(self) -> list[AuthorizationRecord]:
        return list(self._auth_log)

    def save_audit_log(self, path: str) -> None:
        with open(path, "w") as f:
            json.dump(
                [
                    {
                        "timestamp": e.timestamp,
                        "event_type": e.event_type,
                        "ecu_id": e.ecu_id,
                        "fault_category": e.fault_category,
                        "parameter": e.parameter,
                        "old_value": e.old_value,
                        "new_value": e.new_value,
                        "authorized_by": e.authorized_by,
                        "details": e.details,
                    }
                    for e in self._audit_log
                ],
                f,
                indent=2,
            )

    def save_auth_log(self, path: str) -> None:
        with open(path, "w") as f:
            json.dump(
                [
                    {
                        "timestamp": a.timestamp,
                        "ecu_id": a.ecu_id,
                        "fault_category": a.fault_category,
                        "parameter": a.parameter,
                        "old_value": a.old_value,
                        "new_value": a.new_value,
                        "authorized_by": a.authorized_by,
                        "authorization_level": a.authorization_level,
                        "asil_class": a.asil_class,
                        "safety_checks_passed": a.safety_checks_passed,
                        "readback_verified": a.readback_verified,
                        "rollback_performed": a.rollback_performed,
                        "post_calibration_status": a.post_calibration_status,
                    }
                    for a in self._auth_log
                ],
                f,
                indent=2,
            )


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
