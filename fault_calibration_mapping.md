# Fault-to-Calibration Mapping Document

## Project: Elyndra AI-Assisted ECU Diagnostic and Calibration System

### Overview
This document establishes the relationships between diagnosed faults and potentially relevant calibration parameters. It serves as a bridge between Member 2's fault detection/classification output and Member 3's calibration recommendation workflow.

### Mapping Structure
Each entry follows this format:
- **Fault Category**: The type of fault detected
- **Supporting Signals**: OBD-II PIDs or engine measurements that evidence the fault
- **Likely Calibration Parameters**: Calibration parameters that could address or mitigate the fault
- **Recommended Adjustment Type**: How the parameter should be modified
- **Validation Criteria**: How to verify the calibration change is effective

### Detailed Mappings

#### 1. Engine Overheat Condition
- **Fault Category**: Cooling system overheating
- **Supporting Signals**: 
  - Coolant Temperature (PID 0x05) - sustained high values
  - Engine Load (PID 0x01) - elevated under load
- **Likely Calibration Parameters**:
  - `temp_offset` - shift the coolant temperature reading
  - `iat_calibration_offset` - intake air temperature compensation
- **Recommended Adjustment Type**: 
  - Shift: Adjust the coolant temperature sensor reading by a fixed offset
  - If temperature reads 15°C high, apply -15°C offset
- **Validation Criteria**:
  - Post-calibration coolant temp should be within 80-100°C range at operating conditions
  - No DTC P0128 (Thermostat Temperature Below Thermostat Regulating Temperature) after update

#### 2. Engine Lean Condition (Fuel System)
- **Fault Category**: Lean air/fuel mixture
- **Supporting Signals**:
  - Short Term Fuel Trim (STFT) - high positive values
  - Long Term Fuel Trim (LTFT) - high positive values
  - MAF Air Flow (PID 0x0A) - inconsistent with throttle position
  - Engine Load (PID 0x01) - elevated without corresponding power increase
- **Likely Calibration Parameters**:
  - `fuel_pressure_offset` - adjust fuel pressure
  - `fuel injector scaling` - modify injector pulse width scaling
  - `air_fuel_ratio_target` - stoichiometric ratio adjustment
- **Recommended Adjustment Type**: 
  - Scale: Increase fuel delivery if lean
  - Target: Adjust AFR target if consistently lean/rich
- **Validation Criteria**:
  - STFT/LTFT values return to near 0 after adjustment
  - No pending P0171/P0172 (System Too Lean/Rich) DTCs
  - Fuel trims within ±5% at part throttle

#### 3. Throttle Response Delay
- **Fault Category**: Throttle body or pedal position issues
- **Supporting Signals**:
  - Throttle Position (PID 0x11) - sluggish response
  - Accelerator Pedal Position (if available) - delayed correlation
  - Engine Load (PID 0x01) - mismatched with pedal position
- **Likely Calibration Parameters**:
  - `throttle_position_calibration` - offset adjustment
  - `pedal_learning_reset` - reset pedal angle learning
  - `ignition_timing_offset` - timing adjustment for responsiveness
- **Recommended Adjustment Type**: 
  - Offset: Adjust throttle position sensor reading
  - Reset: Force pedal angle learning reset
  - Timing: Advance ignition timing for quicker response
- **Validation Criteria**:
  - Throttle position follows pedal position within 100ms
  - No sticking or hesitation feeling during tip-in
  - Normalized throttle angle vs pedal angle linear relationship

#### 4. Intermittent Misfire
- **Fault Category**: Engine cylinder misfire
- **Supporting Signals**:
  - Engine RPM (PID 0x0C) - RPM fluctuations
  - Fuel Trim values - sudden changes
  - MAF Air Flow (PID 0x0A) - inconsistent during misfire
- **Likely Calibration Parameters**:
  - `ignition_timing_offset` - timing adjustment per cylinder
  - `fuel injector scaling` - per-cylinder fuel adjustment
  - `fuel_pressure_offset` - fuel pressure for proper atomization
- **Recommended Adjustment Type**: 
  - Per-cylinder timing adjustment
  - Per-cylinder fuel scaling
  - Fuel pressure optimization for complete combustion
- **Validation Criteria**:
  - Misfire counter (P0300-P0308) resets or reduces significantly
  - Smooth idle with no rhythmic vibrations
  - Reduced emissions in post-repair testing

#### 5. Transmission Shift Quality Issues
- **Fault Category**: Transmission shift timing/quality
- **Supporting Signals**:
  - Vehicle Speed (PID 0x0D) - inconsistent during shifts
  - Engine Load (PID 0x01) - spikes during shift
  - No OBD-II PIDs directly measure transmission, but related engine params
- **Likely Calibration Parameters**:
  - `fuel_pressure_offset` - line pressure adjustment
  - `ignition_timing_offset` - timing for smooth torque transfer
- **Recommended Adjustment Type**: 
  - Pressure: Adjust line pressure for firm but smooth shifts
  - Timing: Optimize ignition timing for torque gap reduction during shifts
- **Validation Criteria**:
  - Shift quality index improves (no harsh shifts, no slip)
  - No TCC (Torque Converter Clutch) flare
  - Normal shift timing per transmission program selection

### Integration Pipeline

#### Member 2 → Member 3 Workflow
1. **Fault Detection**: Member 2 identifies fault category and confidence
2. **Mapping Lookup**: System consults this document for likely calibration parameters
3. **Parameter Prioritization**: Rank parameters by confidence and relevance
4. **Safety Gate**: Member 4 validates parameter changes are within safe limits
5. **Calibration Recommendation**: Output candidate calibration package

#### Example Data Flow
```
Member 2 Output:
- Fault: "Engine Overheat Condition"
- Confidence: 85%
- Supporting Signals: Coolant Temp = 125°C (limit 120°C)

Consultation:
- fault_calibration_mapping.md → Entry 1: Engine Overheat Condition
- Recommended parameters: temp_offset, iat_calibration_offset

Member 3 Output:
- Calibration Recommendation: Apply -5°C temp_offset
- Safety Validation: Within acceptable range
- Recovery Procedure: Monitor for 50 miles, revert if DTC P0128 returns
```

### Confidence Scoring
Each mapping entry includes a default confidence score (1-5) based on:
- **High Confidence (5)**: Well-established relationship, multiple signal evidence
- **Medium Confidence (3-4)**: Known relationship, limited signal evidence
- **Low Confidence (1-2)**: Speculative, requires validation

Default confidence scores are embedded in the mapping document and can be adjusted based on Member 2's classification confidence.

### Next Steps for Implementation
1. Integrate this mapping into the pipeline's decision engine
2. Add confidence scoring to each mapping entry
3. Create automated parameter prioritization logic
4. Develop validation test procedures for each calibration type
5. Establish fallback procedures for uncertain mappings