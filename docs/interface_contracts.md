# Elyndra – Module Interface Contracts

## 1. Purpose

This document defines the proposed communication contracts between the project modules.

## 2. Acquisition Module Interface

**Input:** Vehicle sensor readings.

**Output:**
- Vehicle identification
- Sensor measurements
- Timestamp
- Operating condition information

## 3. Diagnosis Module Interface

**Input:** Acquired vehicle data.

**Output:**
- Diagnostic status
- Detected fault information
- Model confidence, if available

## 4. Calibration Module Interface

**Input:** Diagnostic results and vehicle operating information.

**Output:**
- Proposed calibration parameters
- Current parameter values
- Proposed parameter values
- Vehicle compatibility information

## 5. Safety Module Interface (Member 4)

**Input:**
- Calibration proposal
- Vehicle information
- Defined safety constraints
- Authorization information

**Output:**
- APPROVED or REJECTED decision
- Validation reasons
- Safety-check results
- Audit information

### 5.1 Detailed Safety Validator Contract

The Member 4 SafetyValidator validates calibration proposals before
they can be accepted.

**Input proposal fields:**

- `current_values`: Current ECU parameter values.
- `proposed_values`: Requested ECU parameter values.
- `compatible_vehicles`: List of compatible vehicle IDs.

**Vehicle information:**

- `vehicle_id`: Identifier of the target vehicle.

**Authorization input:**

- `authorized`: Must be exactly True.

**Validation checks:**

- Proposal structure and parameter consistency.
- Vehicle compatibility.
- Authorization.
- Numeric parameter validity.
- Configured minimum and maximum parameter limits.
- Maximum permitted parameter step sizes.

**Output fields:**

- `decision`: APPROVED or REJECTED.
- `reasons`: List of validation failure reasons.
- `checks`: Individual validation results.
- `audit`: UTC timestamp, vehicle ID and authorization status.

**Safety policy:**

A proposal is rejected if any required validation check fails.
Parameter limits and step sizes must be configured using validated
vehicle-specific constraints. Synthetic test values must not be
treated as actual ECU safety limits.

## 6. Dashboard Interface

**Input:**
- Vehicle information
- Diagnostic results
- Calibration status
- Safety decisions
- System health information

**Output:**
- Visual system status
- Diagnostic information
- Calibration approval or rejection status

## 7. Error Handling

The system should handle:
- Missing input data
- Invalid calibration proposals
- Communication failures
- Unauthorized operations
- Interrupted calibration updates

## 8. Integration Notes

These contracts represent the initial interface design. Actual field names, data types and communication methods must be confirmed with the respective team members before final integration.

Changes to interfaces should be documented to maintain compatibility between modules.
