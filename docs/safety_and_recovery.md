# Safety, Calibration Authorization and Recovery

## 1. Overview

This module implements the safety and recovery responsibilities of Member 4 in the Elyndra project.

It provides configurable calibration safety validation, authorization checks, communication monitoring, rollback and recovery, post-calibration monitoring, and an integrated calibration safety workflow.

The implementation is designed as a software demonstrator. It does not directly control a physical ECU.

## 2. Safety Constraint Validation

File: `src/safety/safety_validator.py`

The SafetyValidator checks calibration proposals against configured constraints.

It verifies:
- Current and proposed parameter values are present.
- Current and proposed parameter names match.
- The vehicle is compatible with the proposal.
- Explicit authorization is provided.
- Parameter values are numeric and finite.
- Proposed values remain within configured minimum and maximum limits.
- Parameter changes do not exceed configured maximum step sizes.

The validator returns an APPROVED or REJECTED decision, validation reasons, individual check results, and audit information.

Safety limits must be configured using verified vehicle-specific engineering specifications. The test values are illustrative only.

## 3. Calibration Authorization

File: `src/safety/authorization.py`

The AuthorizationManager checks:
- Whether the requesting user belongs to the approved user list.
- Whether explicit approval is provided.
- Whether the requested operation is CALIBRATION.

Unauthorized requests are rejected.

This is an application-level authorization check, not a replacement for secure authentication or an ECU security mechanism. Approved identities must come from a trusted identity-management system.

## 4. Communication Failure Handling

File: `src/safety/communication_guard.py`

The CommunicationGuard validates heartbeat timestamps before allowing calibration updates.

It detects:
- Missing heartbeats.
- Stale heartbeats.
- Invalid timezone information.
- Future-dated heartbeat timestamps.

Communication loss or invalid heartbeat information blocks calibration updates.

The heartbeat check is a software-level simulation and is not yet connected to a real vehicle communication interface.

## 5. Rollback and Recovery

File: `src/safety/rollback_manager.py`

The RollbackManager maintains:
- A current configuration.
- A previously accepted safe configuration.
- An update-in-progress state.

It supports:
- Beginning a calibration update.
- Completing an update.
- Restoring the previous safe configuration.
- Recovering from an interrupted update.

The current implementation stores state in memory. Persistent recovery after a process crash or power loss requires durable storage and an atomic ECU update mechanism.

## 6. Post-Calibration Monitoring

File: `src/safety/post_calibration_monitor.py`

The PostCalibrationMonitor checks measurements against configurable minimum and maximum limits.

It identifies:
- Measurements within configured limits.
- Measurements outside safe limits.
- Missing measurements.
- Invalid and non-finite values.

An alert or invalid measurement recommends rollback.

The configured monitoring limits must be validated against actual vehicle engineering requirements before hardware use.

## 7. Integrated Calibration Safety Workflow

File: `src/safety/calibration_workflow.py`

The CalibrationSafetyWorkflow coordinates the safety modules.

Processing sequence:

1. Check communication heartbeat.
2. Verify calibration authorization.
3. Validate the calibration proposal.
4. Confirm that the applied configuration matches the validated proposal.
5. Begin the simulated update.
6. Evaluate post-calibration measurements.
7. Complete the update if monitoring succeeds.
8. Roll back if monitoring fails.

Possible workflow outcomes include:

| Status | Meaning |
|---|---|
| COMPLETED | Calibration simulation completed successfully |
| REJECTED_COMMUNICATION | Communication check failed |
| REJECTED_AUTHORIZATION | User authorization failed |
| REJECTED_SAFETY | Proposal failed safety validation |
| REJECTED_CONFIGURATION_MISMATCH | Applied configuration differs from validated values |
| ROLLED_BACK | Monitoring failure caused restoration of the safe configuration |
| RECOVERY_REQUIRED | An exception occurred during update processing |

## 8. Testing

Safety tests are located in `tests/safety/`.

The test suite covers:
- Safety range and step-size validation.
- Vehicle compatibility.
- Authorization and rejection.
- Heartbeat validation and communication loss.
- Rollback and interrupted-update recovery.
- Post-calibration monitoring.
- Integrated workflow success and failure scenarios.

The latest complete project test run reported **82 passed in 6.01 seconds**.

## 9. Limitations and Future Integration

The current implementation is a software demonstrator.

- Connect to the actual CAN communication pipeline.
- Integrate the trained diagnosis and anomaly-detection models.
- Obtain verified vehicle-specific safety limits.
- Implement secure authentication and authorization.
- Add durable rollback and power-loss recovery.
- Validate using hardware-in-the-loop and controlled vehicle testing.

No physical ECU calibration or hardware-level safety guarantee is claimed.

## 10. Member 4 Contribution

Member 4 provides generalization, OOD detection, integration, safety validation, calibration authorization, communication monitoring, rollback, recovery, and post-calibration monitoring.
