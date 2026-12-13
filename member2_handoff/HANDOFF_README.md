# ELYNDRA - Member 2 Dataset Handoff

## Contents

The features folder contains five processed CAN
traffic feature datasets:

- normal_features.csv
- dos_features.csv
- fuzzy_features.csv
- rpm_features.csv
- gear_features.csv

FEATURE_DATA_GUIDE.md explains the columns,
candidate model inputs, target labels and limitations.

## Important

- This dataset supports CAN traffic anomaly detection.
- HCRL attack labels represent injected CAN traffic,
  not confirmed mechanical vehicle faults.
- Do not use normal_frames, attack_frames,
  attack_ratio or target_label as model predictors.
- Use leakage-resistant training and testing splits.
- A verified vehicle-specific DBC is still needed
  to decode physical vehicle signals.

See FEATURE_DATA_GUIDE.md before model training.
