"""Calibration Parameters Module

Provides PID definitions, ranges, fault relationships, and calibration adjustment types
for the AI-assisted ECU diagnostic and calibration system.

Author: Pipeline Module v1.0
"""

# PID definitions
PID_DEFINITIONS = {
    "0x05": {
        "name": "Coolant Temperature",
        "unit": "°C",
        "range": "[40, 120]",
        "description": "Engine coolant temperature measurement",
        "faults_related": ["Overheating condition", "Thermostat stuck closed", "Temperature sensor failure"],
        "calibration_adjustments": [
            {"parameter": "temp_offset", "adjustment_type": "shift", "default": 0.0}
        ]
    },
    "0x0D": {
        "name": "Vehicle Speed",
        "unit": "km/h",
        "range": "[0, 250]",
        "description": "Vehicle speed measurement",
        "faults_related": ["Speed sensor failure", "Wheel speed sensor intermittent", "Transmission slip detection"],
        "calibration_adjustments": [
            {"parameter": "speed_calibration_factor", "adjustment_type": "scale", "default": 1.0}
        ]
    },
    "0x0C": {
        "name": "Engine RPM",
        "unit": "RPM",
        "range": "[idle, 8000]",
        "description": "Engine revolutions per minute",
        "faults_related": ["Idle air control malfunction", "Fuel system lean/rich", "Ignition misfire"],
        "calibration_adjustments": [
            {"parameter": "idle_speed_setpoint", "adjustment_type": "setpoint", "default": 800},
            {"parameter": "fuel_trim_correction", "adjustment_type": "additive", "default": 0.0}
        ]
    },
    "0x11": {
        "name": "Throttle Position",
        "unit": "%",
        "range": "[0, 100]",
        "description": "Throttle valve position percentage",
        "faults_related": ["Throttle position sensor drift", "Electronic throttle control malfunction", "Accelerator pedal position sensor failure"],
        "calibration_adjustments": [
            {"parameter": "throttle_position_calibration", "adjustment_type": "offset", "default": 0.0},
            {"parameter": "pedal_learning_reset", "adjustment_type": "reset", "default": False}
        ]
    },
    "0x01": {
        "name": "Engine Load",
        "unit": "%",
        "range": "[0, 100]",
        "description": "Calculated engine load percentage",
        "faults_related": ["MAF sensor error", "Fuel trim system malfunction", "Compression loss"],
        "calibration_adjustments": [
            {"parameter": "air_fuel_ratio_target", "adjustment_type": "target", "default": 14.7},
            {"parameter": "fuel_injector_scaling", "adjustment_type": "scale", "default": 1.0}
        ]
    },
    "0x0A": {
        "name": "MAF Air Flow",
        "unit": "g/s",
        "range": "[0, 500]",
        "description": "Mass air flow rate",
        "faults_related": ["MAF sensor contamination", "Intake air leak", "Engine vacuum leaks"],
        "calibration_adjustments": [
            {"parameter": "maf_calibration_factor", "adjustment_type": "scale", "default": 1.0},
            {"parameter": "intake_air_temp_compensation", "adjustment_type": "additive", "default": 0.0}
        ]
    }
}


def get_pid_definition(pid_hex: str) -> dict:
    """Get PID definition by hex string (case-insensitive)."""
    pid_hex = pid_hex.lower()
    return PID_DEFINITIONS.get(pid_hex)


def list_all_pids() -> list:
    """List all defined PID hex keys."""
    return list(PID_DEFINITIONS.keys())


def validate_pid_value(pid_hex: str, value: float) -> bool:
    """Validate if a PID value is within acceptable range."""
    pid_def = get_pid_definition(pid_hex)
    if pid_def is None:
        return False
    
    range_str = pid_def.get("range", "[0, 100]")
    # Try to parse numeric range
    try:
        range_clean = range_str.strip("[]")
        parts = range_clean.split(",")
        if len(parts) == 2:
            min_val = float(parts[0].strip())
            max_val = float(parts[1].strip())
            return min_val <= value <= max_val
        # Handle special range like "[idle, 8000]"
        elif "idle" in range_str.lower():
            # For idle ranges, check if value is reasonable (not > 8000)
            return value <= 8000 and value > 0
        else:
            # Cannot parse, assume valid
            return True
    except (ValueError, TypeError):
        # Cannot parse range, assume valid
        return True


# Example usage
if __name__ == "__main__":
    # Example: Get RPM definition and validate a value
    rpm_def = get_pid_definition("0x0C")
    if rpm_def:
        print(f"RPM Definition: {rpm_def['name']}")
        print(f"Range: {rpm_def['range']}")
        print(f"Value 3000 valid: {validate_pid_value('0x0C', 3000)}")
        print(f"Value 9999 valid: {validate_pid_value('0x0C', 9999)}")
    
    # List all PIDs
    print("\nAll defined PIDs:")
    for pid in list_all_pids():
        defn = get_pid_definition(pid)
        if defn:
            print(f"  {pid}: {defn['name']} ({defn['unit']})")