from collections.abc import Mapping

from src.safety.authorization import AuthorizationManager
from src.safety.communication_guard import CommunicationGuard
from src.safety.post_calibration_monitor import PostCalibrationMonitor
from src.safety.rollback_manager import RollbackManager
from src.safety.safety_validator import SafetyValidator


class CalibrationSafetyWorkflow:
    """Coordinates authorization, safety checks and recovery."""

    def __init__(
        self,
        authorization_manager: AuthorizationManager,
        safety_validator: SafetyValidator,
        communication_guard: CommunicationGuard,
        rollback_manager: RollbackManager,
        post_calibration_monitor: PostCalibrationMonitor,
        approved_users,
    ):
        self.authorization_manager = authorization_manager
        self.safety_validator = safety_validator
        self.communication_guard = communication_guard
        self.rollback_manager = rollback_manager
        self.post_calibration_monitor = post_calibration_monitor
        self.approved_users = set(approved_users)

    def execute(
        self,
        authorization_request,
        proposal,
        vehicle_info,
        heartbeat,
        proposed_configuration,
        post_calibration_measurements,
        now=None,
    ):
        communication = self.communication_guard.check(heartbeat, now)

        if not communication["allow_update"]:
            return {
                "status": "REJECTED_COMMUNICATION",
                "reason": communication,
            }

        authorization = self.authorization_manager.authorize(
            authorization_request,
            self.approved_users,
        )

        if not authorization["authorized"]:
            return {
                "status": "REJECTED_AUTHORIZATION",
                "reason": authorization,
            }

        validation = self.safety_validator.validate(
            proposal,
            vehicle_info,
            authorized=True,
        )

        if validation["decision"] != "APPROVED":
            return {
                "status": "REJECTED_SAFETY",
                "reason": validation,
            }

        if (
            not isinstance(proposed_configuration, Mapping)
            or not isinstance(proposal.get("proposed_values"), Mapping)
            or dict(proposed_configuration) != dict(proposal["proposed_values"])
        ):
            return {
                "status": "REJECTED_CONFIGURATION_MISMATCH",
                "reason": "Applied configuration does not match validated values.",
            }

        try:
            self.rollback_manager.begin_update(proposed_configuration)

            monitoring = self.post_calibration_monitor.evaluate(
                post_calibration_measurements
            )

            if monitoring["rollback_recommended"]:
                recovery = self.rollback_manager.rollback(
                    "Post-calibration monitoring failed"
                )
                return {
                    "status": "ROLLED_BACK",
                    "authorization": authorization,
                    "validation": validation,
                    "monitoring": monitoring,
                    "recovery": recovery,
                }

            self.rollback_manager.complete_update(mark_as_safe=True)

            return {
                "status": "COMPLETED",
                "authorization": authorization,
                "validation": validation,
                "monitoring": monitoring,
                "configuration": self.rollback_manager.current_configuration,
            }

        except Exception as exc:
            recovery = self.rollback_manager.recover_after_interruption()

            return {
                "status": "RECOVERY_REQUIRED",
                "error": str(exc),
                "recovery": recovery,
            }
