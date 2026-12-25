# Member 4 - Vehicle Pipeline Integration

## 1. Purpose

The vehicle pipeline coordinates the Member 4 OOD detection component,
a diagnosis function, and a safety validation function.

It provides a common integration structure without requiring the other
team members' modules to be imported directly.

## 2. Processing flow

The current pipeline follows these stages:

1. Receive vehicle data as a pandas DataFrame.
2. Run OOD prediction on the incoming data.
3. Reject the batch if any record is classified as
   OUT_OF_DISTRIBUTION.
4. Pass in-distribution data to the configured diagnosis function.
5. Check that the diagnosis function returns a mapping.
6. Pass the diagnosis result to the safety validator.
7. Accept completion only when the safety validator returns
   an explicit Python boolean value of True.

## 3. Main implementation files

- `src/integration/vehicle_pipeline.py`
  Coordinates OOD detection, diagnosis, and safety validation.

- `src/integration/diagnosis_adapter.py`
  Selects the configured model features in the expected order and
  passes them to an injected prediction function.

- `src/generalization/ood_detection.py`
  Provides the OOD detection implementation.

## 4. Pipeline result statuses

- `REJECTED_OOD`: At least one input record is classified as OOD.
- `REJECTED_SAFETY`: The safety validator rejects the diagnosis.
- `COMPLETED`: Diagnosis and safety validation both complete successfully.

Invalid diagnosis output or a non-boolean safety response raises an
exception rather than being treated as approval.

## 5. OOD detector preparation

The OOD detector must be fitted using reference training data and
calibrated using separate validation data before the pipeline is used.

The pipeline calls `predict()`; it does not fit or calibrate the
detector automatically.

## 6. Current integration boundary

The diagnosis function and safety validator are injected into the
pipeline. The diagnosis adapter also accepts an injected prediction
function.

This allows the interfaces to be connected to the team's actual
diagnosis implementation once its final input features, preprocessing,
and prediction output format are confirmed.

## 7. Current safety limitation

The current safety validator receives the diagnosis result. It is a
preliminary integration callback, not yet the complete calibration
safety gate.

Calibration parameter limits, step-size checks, vehicle compatibility,
authorization, communication failures, rollback, and recovery still
require their corresponding implementations and verified interfaces.

## 8. Current project integration status

Implemented and tested:
- Dataset splitting with group-leakage checks.
- Group-based generalization evaluation.
- OOD detection and calibration.
- Diagnosis adapter interface.
- OOD-first vehicle pipeline.
- Safety validator response checking.
- Integration tests.

Still requiring real team integration:
- Member 1 CAN acquisition and decoded vehicle data.
- Member 2 trained diagnosis model and its actual feature/output interface.
- Full calibration proposal validation and authorization.
- Communication failure handling and rollback/recovery.
- End-to-end testing with actual team modules and representative vehicle data.

The current integration tests use controlled test doubles and sample
data. Passing these tests does not establish real-vehicle validation.
