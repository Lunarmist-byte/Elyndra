# Out-of-Distribution Detection

## Purpose

The Member 4 OOD detector identifies vehicle observations that differ
significantly from the reference operating data.

It uses Isolation Forest and configurable numerical feature columns.

## Input interface

The detector accepts a pandas DataFrame. CSV datasets can be loaded
using pandas:

    import pandas as pd

    data = pd.read_csv("vehicle_data.csv")

The feature columns must be selected according to the actual dataset
schema supplied by the acquisition and diagnosis modules.

Do not use vehicle IDs, trip IDs, timestamps, labels, or other
identifiers as numerical model features.

## Training and calibration

Use separate training and validation datasets:

    from src.generalization.ood_detection import OODDetector

    features = ["feature_1", "feature_2", "feature_3"]

    detector = OODDetector(
        feature_columns=features,
        validation_quantile=0.95,
        random_state=42,
    )

    detector.fit(training_data)
    detector.calibrate(validation_data)

Replace the example feature names with actual numerical feature
columns from the vehicle dataset.

The test dataset must remain untouched during model fitting and
threshold calibration.

## Evaluating incoming data

    result = detector.predict(incoming_data)

    print(result.predictions)

The prediction table contains:

- anomaly_score: higher values indicate more unusual observations.
- threshold: calibrated anomaly-score threshold.
- status: IN_DISTRIBUTION or OUT_OF_DISTRIBUTION.

The detector requires the same configured feature columns and
preprocessing pipeline for incoming observations.

## Missing and invalid data

Missing values can be imputed using medians learned from training data.

The detector rejects:
- Missing required feature columns.
- Entirely missing training features.
- Infinite values.
- Non-numeric non-null feature values.
- Empty datasets.

## Safety integration

OOD detection is not a calibration authorization mechanism.

An OUT_OF_DISTRIBUTION result must be forwarded to the safety
validation workflow. Calibration must not be approved solely because
the OOD detector reports IN_DISTRIBUTION.

## Validation status

The implementation has been tested using synthetic vehicle-like data.

Validation against the actual Member 2 dataset and integrated
vehicle pipeline is still pending.
