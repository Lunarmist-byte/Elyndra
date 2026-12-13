
# ELYNDRA - CAN Feature Dataset Guide

## 1. Overview

This module processes raw CAN traffic and exports
time-window-based numerical features for AI analysis.

Current datasets:
- Normal CAN traffic
- DoS attack traffic
- Fuzzy attack traffic
- RPM spoofing traffic
- Gear spoofing traffic

The current AI objective is CAN traffic anomaly detection.
It does not yet perform confirmed mechanical fault diagnosis.

## 2. Feature Files

All files are stored in the features/ directory.

| File | Windows |
|---|---:|
| normal_features.csv | 508 |
| dos_features.csv | 2813 |
| fuzzy_features.csv | 2950 |
| rpm_features.csv | 2436 |
| gear_features.csv | 2433 |

Total: 11,140 windows.

## 3. Column Descriptions

| Column | Description |
|---|---|
| window_start | Start timestamp |
| window_end | End timestamp |
| total_frames | Total CAN frames |
| unique_can_ids | Number of unique CAN IDs |
| frames_per_second | Frame count per one-second window |
| mean_frames_per_can_id | Average frames per CAN ID |
| max_frames_per_can_id | Maximum frames for one CAN ID |
| min_frames_per_can_id | Minimum frames for one CAN ID |
| std_frames_per_can_id | Standard deviation of ID counts |
| out_of_order_timestamps | Out-of-order timestamp count |
| normal_frames | Number of regular frames |
| attack_frames | Number of attack frames |
| attack_ratio | Proportion of attack frames |
| target_label | Window-level label |

## 4. Candidate AI Input Features

Initially consider:

- total_frames
- unique_can_ids
- frames_per_second
- mean_frames_per_can_id
- max_frames_per_can_id
- min_frames_per_can_id
- std_frames_per_can_id
- out_of_order_timestamps

These features require further evaluation for usefulness,
redundancy and dataset-specific bias.

## 5. Excluded Predictor Columns

Do not use these as model inputs:

- normal_frames
- attack_frames
- attack_ratio
- target_label

They contain ground-truth information or are directly
derived from frame labels.

Also exclude raw timestamps from model inputs unless
a justified temporal representation is designed.

## 6. Target Label Interpretation

- normal: No attack frames in the window.
- mixed: Both regular and attack frames are present.
- attack: Only attack frames are present.
- unlabeled: No recognized frame labels.

The current one-second exports contain normal and
mixed windows. No attack-only windows were observed.

A mixed window must not automatically be treated as
a fully malicious window.

Possible initial experiment:
- normal = 0
- mixed = 1

This is a preliminary attack-presence classification
task, not a definitive fault diagnosis task.

## 7. Data Splitting and Evaluation

- Avoid random splitting of adjacent windows.
- Keep related time periods together during splitting.
- Evaluate performance separately for each attack type.
- Use precision, recall, F1-score and confusion matrix.
- Evaluate generalization on attack types not used
  during training where possible.
- Check class imbalance before model training.

## 8. Important Limitations

1. HCRL labels represent injected CAN traffic,
   not confirmed mechanical vehicle faults.
2. Current features describe CAN traffic patterns.
3. Physical signals such as RPM, speed and throttle
   have not yet been decoded from these datasets.
4. A verified vehicle-specific DBC or documented
   signal mapping is required for signal decoding.
5. Dataset-level validation does not prove
   generalization to every vehicle.

## 9. Recommended Next Steps

- Evaluate different time-window sizes.
- Define a mixed-window training policy.
- Establish leakage-resistant train/test splits.
- Evaluate generalization across attack types.
- Add decoded vehicle signals when verified mappings
  become available.
- Integrate genuine fault datasets for mechanical
  fault diagnosis.
