# Member 4 - System Validation and Performance Report

**Project:** Elyndra - AI-Assisted ECU Diagnostic and Calibration System  
**Role:** Member 4 - Safety, Generalization and System Integration  
**Branch:** aleesha  
**Validation date:** 29 December 2026

## 1. Objective

This report records the implementation and software-level validation of
Member 4 responsibilities covering dataset generalization, out-of-distribution
detection, safety checks, authorization, communication monitoring,
rollback and independent pipeline preparation.

## 2. Implemented Components

### 2.1 Dataset Generalization
- Group-based dataset splitting.
- Leakage prevention across configured vehicle, trip or condition groups.
- Overall and group-wise MAE, RMSE and R2 evaluation.
- Held-out group evaluation with overlap rejection.

### 2.2 Out-of-Distribution Detection
- Isolation Forest-based OOD detector.
- Training on reference data and calibration on separate validation data.
- Detection of unusual observations.
- Input validation for missing features and infinite values.

### 2.3 Safety and Authorization
- Configurable parameter range validation.
- Maximum parameter-step validation.
- Vehicle compatibility checks.
- Explicit authorization checks.
- Application-level authorization manager and audit information.

### 2.4 Communication and Recovery
- Heartbeat freshness validation.
- Blocking updates when communication is missing or stale.
- In-memory configuration snapshots.
- Rollback and simulated interrupted-update recovery.

### 2.5 Post-Calibration Monitoring
- Configurable measurement limits.
- Detection of invalid or out-of-range measurements.
- Rollback recommendation when monitoring fails.

### 2.6 Independent Pipeline Preparation
- Diagnosis adapter interface.
- OOD screening before diagnosis.
- Safety callback before pipeline completion.
- Rejection of OOD observations and unsafe results.

## 3. Software Test Results

Command executed:

    python -m pytest -v

Result:

    87 passed in 5.96s

All 87 collected automated tests passed.

The tests cover:
- Dataset splitting and group leakage prevention.
- Generalization metrics and held-out group evaluation.
- OOD model fitting, calibration and prediction.
- Diagnosis adapter input and output validation.
- Independent pipeline acceptance and rejection paths.
- Authorization decisions.
- Safety proposal validation.
- Communication heartbeat checks.
- Post-calibration monitoring.
- Rollback and interrupted-update recovery.
- Calibration workflow behaviour.

## 4. Safety Behaviour

The implementation follows a fail-closed approach for the tested
authorization, compatibility, parameter-limit and communication checks.

A proposal is not approved when required checks fail. Monitoring failures
trigger rollback behaviour in the simulated workflow.

Actual vehicle-specific parameter limits must be supplied and verified
before deployment. The test limits are configurable test values, not
certified ECU safety limits.

## 5. Validation Limitations

The current results establish software-level behaviour using automated
tests and controlled test data.

The following activities remain pending:
- Validation using the actual Member 2 model and project dataset.
- Confirmation of real vehicle-specific safety limits with Member 3.
- Connection to the actual CAN acquisition and diagnosis modules.
- Team-level integration coordinated by Amal.
- Dashboard and complete end-to-end testing.
- Physical ECU write/readback and hardware-in-the-loop testing.
- Validation of persistent rollback and recovery across process or
  power interruption.

The current rollback manager uses in-memory state and does not prove
recovery after an actual system crash or ECU power loss.

The independent pipeline is an integration preparation component;
it is not evidence that the complete team system is already integrated.

## 6. Conclusion

Member 4's independent software components for generalization, OOD
detection, safety validation, authorization, communication monitoring,
rollback simulation and post-calibration monitoring have been implemented
and passed the current automated test suite.

The latest test run completed with 87 passing tests and no failures.

Final system acceptance remains dependent on team integration, real
project data, vehicle-specific safety configuration and hardware validation.
