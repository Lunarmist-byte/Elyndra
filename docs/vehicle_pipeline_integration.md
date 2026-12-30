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

## 9. Held-out Generalization Evaluation

The generalization evaluation module supports evaluation on groups
that are completely excluded from the training dataset.

Implementation:
- `src/generalization/generalization_evaluation.py`

The `evaluate_held_out_generalization()` function:

1. Accepts separate training and test DataFrames.
2. Checks that the selected grouping column exists in both datasets.
3. Rejects missing group identifiers.
4. Checks that training and test groups do not overlap.
5. Rejects overlapping groups to prevent data leakage.
6. Evaluates supplied actual and predicted target values on the
   held-out test dataset.
7. Calculates overall and group-wise MAE, RMSE, and R-squared metrics.
8. Optionally saves the evaluation reports as CSV files.

Supported grouping dimensions:
- Vehicle ID (`vehicle_id`)
- Trip ID (`trip_id`)
- Operating condition (`condition`)

Generated reports:
- `held_out_overall_metrics.csv`
- `held_out_group_metrics.csv`

The function verifies group separation and evaluates supplied
predictions. It does not train a model or independently verify
how the predictions were generated.

Automated tests cover all three grouping dimensions, overlapping
groups, missing group identifiers, and report generation.
