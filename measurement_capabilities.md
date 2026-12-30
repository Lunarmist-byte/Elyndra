# Measurement Capabilities Documentation

## Project: Elyndra AI-Assisted ECU Diagnostic and Calibration System

### Overview
This document defines the measurement capabilities of the system, including what parameters can be captured, their ranges, accuracy, and how they relate to the overall diagnostic and calibration workflow.

### Measurement Categories

#### 1. Engine Performance Measurements
| Parameter | PID | Range | Accuracy | Primary Use |
|-----------|-----|-------|----------|-------------|
| Engine RPM | 0x0C | [idle, 8000] RPM | ±5 RPM | Fuel timing, ignition timing, vibration analysis |
| Vehicle Speed | 0x0D | [0, 250] km/h | ±2 km/h | Transmission shift quality, speed limiter validation |
| Engine Load | 0x01 | [0, 100] % | ±2% | Fuel map enrichment, torque calculation |
| Throttle Position | 0x11 | [0, 100] % | ±1% | Air intake optimization, emissions control |
| MAF Air Flow | 0x0A | [0, 500] g/s | ±5% g/s | Fuel calculation, emission control |

#### 2. Engine Condition Measurements
| Parameter | PID | Range | Accuracy | Primary Use |
|-----------|-----|-------|----------|-------------|
| Coolant Temperature | 0x05 | [40, 120] °C | ±1°C | Overheat detection, thermostat testing |
| Battery Voltage | 0x09 | [8.0, 16.0] V | ±0.1V | Charging system health, electrical system diagnosis |
| Intake Air Temperature | Not in XCP_SIGNALS (extendable) | [-40, 60] °C | ±1°C | Air density calculation, fuel adjustment |

#### 3. Driver Input Measurements
| Parameter | PID | Range | Accuracy | Primary Use |
|-----------|-----|-------|----------|-------------|
| Accelerator Pedal Position | 0x0F | [0, 100] % | ±1% | Throttle response, pedal feel analysis |
| Engine Load (calculated) | 0x01 | [0, 100] % | ±2% | Performance monitoring, fuel economy |

#### 4. Diagnostic Measurements
| Parameter | PID | Range | Primary Use |
|-----------|-----|-------|-------------|
| Oxygen Sensor Voltage | 0x08, 0x40, 0x41 | [0.1, 1.0] V | Heated oxygen sensor diagnosis |
| Oxygen Sensor Circuit | 0x0A | Status | Heater circuit diagnosis |
| Fuel Pressure | Not in standard XCP_SIGNALS (extendable) | [20, 80] psi | Fuel system diagnosis |
| Timing Advance | Not in standard XCP_SIGNALS (extendable) | [°BTDC] | Ignition system diagnosis |

### Data Quality Requirements

#### Signal Quality Thresholds
- **Valid Range**: Must be within parameter-specific ranges
- **Rate of Change**: Maximum 50% per second for most parameters
- **Sampling Rate**: Minimum 1 Hz, recommended 10 Hz for transient analysis
- **Signal Stability**: No more than 3 consecutive outliers per 100 readings

#### Outlier Detection
- **Z-Score Method**: Values beyond 3 standard deviations from rolling mean
- **Fixed Threshold**: Values beyond 3σ from expected range
- **Pattern Detection**: Repeated oscillations indicate sensor or electrical issues

### Calibration Integration Points

#### 1. Real-Time Parameter Monitoring
- System continuously captures all available PID values
- Deviations from baseline trigger diagnostic flags
- Adaptive thresholds based on driving conditions (engine temp, load, etc.)

#### 2. Post-Analysis Calibration Validation
- After calibration changes, measure parameter shifts
- Compare before/after values for each relevant PID
- Validate that changes solve the original issue without introducing new problems

#### 3. Parameter Correlation Analysis
- System identifies correlated parameter groups
- Examples:
  - RPM vs Load: Expected relationship for torque calculation
  - Coolant Temp vs IAT: Both affect air density and fuel calculation
  - Throttle Position vs Pedal Position: Should be linear relationship

### Extended PID Support
The system supports extending beyond the default 13 PIDs:

#### Adding New PIDs
1. Define PID in XCP_SIGNALS dictionary with:
   - Human-readable name
   - Scale function (conversion from raw byte value)
2. Add to measurement capabilities table
3. Include in fault-calibration mappings if applicable
4. Update unit detection logic if unusual range

#### Example: Adding Oxygen Sensor 1 Voltage
```python
# In XCP_SIGNALS dict:
0x08: ("Oxygen Sensor 1 Voltage", lambda x: round(x / 1000, 3)),  # V

# In measurement capabilities table:
# Add row for Oxygen Sensor 1 Voltage with appropriate range and accuracy

# In fault mappings:
# Add entry for "O2 Sensor Lazy" fault type
```

### Data Pipeline Integration

#### 1. Capture Phase
```python
# Pseudocode for measurement capture
measurements = reader.read_ecu('--interface xcplite', '--logfile data.log')
measurements_dict = dict(measurements['live_data'])

# Extract key parameters
rpm = measurements_dict[0x0C][0]  # Engine RPM
speed = measurements_dict[0x0D][0]  # Vehicle speed
coolant = measurements_dict[0x05][0]  # Coolant temperature
```

#### 2. Analysis Phase
```python
# Pseudocode for parameter analysis
def analyze_measurements(measurements):
    issues = []
    
    # Check RPM within operating range
    if measurements['RPM'] < 600 or measurements['RPM'] > 7000:
        issues.append('RPM outside normal operating range')
    
    # Check coolant temperature
    if measurements['Coolant Temp'] > 120:
        issues.append('Engine overheating detected')
    
    # Check for sensor faults
    if measurements['Battery Voltage'] < 12.5:
        issues.append('Potential charging system issue')
    
    return issues
```

#### 3. Calibration Feedback Phase
```python
# Pseudocode for calibration validation
def validate_calibration(before_measurements, after_measurements, fault_type):
    improvements = []
    new_issues = []
    
    for param in relevant_params[ fault_type ]:
        before = before_measurements[param]
        after = after_measurements[param]
        delta = after - before
        
        if abs(delta) > threshold[param]:
            improvements.append(f'{param}: changed by {delta}{units[param]}')
        else:
            new_issues.append(f'{param}: no significant change detected')
    
    return improvements, new_issues
```

### File Structure
```
elyndra/
├── ecu_reader.py          # Main reader script
├── calibration_parameters.json  # PID definitions and ranges
├── fault_calibration_mapping.md  # Fault-to-calibration relationships
├── measurement_capabilities.md   # Measurement ranges and quality
├── README_tracking.md        # Change tracking
└── CHANGELOG.md            # Version history
```

### Integration with Pipeline Members

#### Member 1 (CAN Data Acquisition)
- Provides raw CAN data to ecu_reader.py
- Ensures timestamp accuracy and signal filtering
- Handles CAN bus errors and message loss

#### Member 2 (AI Diagnosis and Fault Detection)
- Consumes measurement data from ecu_reader.py
- Uses measurement_capabilities.md for signal definitions
- References fault_calibration_mapping.md for parameter relationships
- Outputs fault categories and confidence scores

#### Member 3 (ECU Calibration, Remapping and Hot Calibration)
- Receives fault categories from Member 2
- Uses fault_calibration_mapping.md for parameter selection
- Applies calibration changes based on measurement_capabilities.md ranges
- Member 4 validates changes against safety limits

#### Member 4 (Safety, Generalization and System Integration)
- Validates all calibration changes against safety thresholds
- Ensures generalizations hold across vehicle types
- Implements rollback procedures if calibrations cause issues
- Maintains dataset splitting rules to prevent data leakage