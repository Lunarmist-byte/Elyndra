# Cross-Vehicle and Cross-Domain Generalization Analysis

## 1. Purpose

This document describes the evaluation of model prediction performance
across different vehicles, trips and operating conditions.

The objective is to identify performance differences between groups
and assess whether the diagnostic model generalizes beyond the
conditions represented in its training data.

## 2. Evaluation Dimensions

The evaluation supports three grouping dimensions:

- Vehicle generalization: `vehicle_id`
- Trip generalization: `trip_id`
- Operating-condition generalization: `condition`

## 3. Evaluation Metrics

The following regression metrics are calculated:

- Mean Absolute Error (MAE)
- Root Mean Squared Error (RMSE)
- Coefficient of Determination (R2)

Lower MAE and RMSE indicate smaller prediction errors.
R2 describes how well predictions explain the variation in actual values.

## 4. Implementation

The implementation is provided by:

`src/generalization/generalization_evaluation.py`

The `evaluate_generalization()` function calculates overall and
group-wise metrics.

The `evaluate_held_out_generalization()` function additionally
checks that training and test groups do not overlap before
evaluating supplied test predictions.

## 5. Leakage Prevention

Training and test datasets must contain completely separate groups
for the selected grouping dimension.

The implementation rejects:
- Missing group identifiers.
- Missing grouping columns.
- Overlapping training and test groups.

Separate evaluations should be performed for vehicle, trip and
operating-condition grouping.

## 6. Interpretation

Group-wise metrics can reveal differences in prediction performance.

For example:
- Higher MAE for one vehicle may indicate vehicle-specific differences.
- Higher error under high-load conditions may indicate operating-domain
  sensitivity.
- Poor performance on held-out trips may indicate limited
  generalization to unseen trips.

These observations require investigation and should not automatically
be interpreted as proof of a particular physical cause.

## 7. Current Validation Status

Automated tests cover:
- Vehicle-wise evaluation.
- Trip-wise evaluation.
- Operating-condition evaluation.
- Held-out group separation.
- Leakage rejection.
- CSV report generation.

The automated tests use controlled sample data.

Actual cross-vehicle performance conclusions require evaluation
using the team's real dataset and trained model predictions.

## 8. Limitations and Future Work

- Connect the evaluation to the final Member 2 trained model.
- Evaluate actual unseen vehicle datasets.
- Compare performance across real operating conditions.
- Investigate domain differences and model degradation.
- Record benchmark results in the final system validation report.

