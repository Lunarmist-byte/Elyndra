# System-Level Requirements and Interfaces

## 1. Project Overview

Project: Elyndra – AI-Based Intelligent ECU Extension for Predictive Vehicle Diagnostics

Module: Member 4 – Safety, Generalization and System Integration

## 2. Objective

To ensure that the system operates reliably across supported vehicle conditions, prevents unsafe calibration actions, and integrates all project modules into a complete demonstrator.

## 3. System Requirements

### 3.1 Functional Requirements

- The system shall accept vehicle data from the acquisition module.
- The system shall support diagnosis and calibration workflows.
- The system shall validate calibration proposals before approval.
- The system shall reject unsafe or incompatible calibration proposals.
- The system shall support authorization and approval mechanisms.
- The system shall handle communication failures and interrupted updates safely.
- The system shall support rollback and recovery.
- The system shall monitor system behaviour after calibration.
- The system shall provide information to the dashboard.

### 3.2 Generalization Requirements

- Training, validation and testing datasets shall be separated to prevent data leakage.
- The system shall evaluate performance on unseen vehicles or trips.
- Cross-vehicle performance shall be evaluated.
- Differences between operating conditions shall be investigated.
- Unfamiliar operating conditions shall be identified using out-of-distribution detection.

### 3.3 Safety Requirements

- Calibration proposals shall undergo safety validation.
- Invalid proposals shall be rejected.
- Unauthorized calibration operations shall not be permitted.
- Interrupted updates shall not leave the system in an unsafe state.
- Recovery shall restore a known safe configuration.

## 4. Module Interfaces

| Module | Expected input | Expected output |
|---|---|---|
| Acquisition | Vehicle sensor data | Processed vehicle data |
| Diagnosis | Vehicle data | Diagnostic results |
| Calibration | Diagnostic results | Calibration proposal |
| Safety (Member 4) | Calibration proposal and safety limits | Approval or rejection |
| Dashboard | Module outputs and system status | Visual monitoring |

Note: These are proposed interfaces and must be aligned with the actual implementations of the respective team members.

## 5. Member 4 Responsibilities

- Dataset splitting and leakage prevention.
- Cross-vehicle and cross-condition evaluation.
- Out-of-distribution detection.
- Safety constraint validation.
- Authorization and approval.
- Failure handling and recovery.
- Rollback validation.
- Post-calibration monitoring.
- Integration and end-to-end testing.

## 6. Initial Integration Strategy

Each module will be developed and tested independently before integration.

The integrated system will be evaluated using functional tests, safety tests, generalization tests and end-to-end tests.

## 7. Expected Outcome

A reliable and integrated demonstrator that evaluates vehicle data, supports safe calibration decisions and handles unexpected operating conditions.
