# ecu_reader.py - Tracking Readme

## Version 3.1 - Generalized ECU Support and Data-Derived Safety Limits

### Changes from V3.0

#### Added
- **Full ECU type generalization** - The reader now works with any ECU type by detecting ECU IDs from the data
  - Detected ECU types: `xcp_ecu`, `modern_ecu`, `generic_ecu`, `isi_ecu`, `compact_ecu`, `standard_ecu`, `unknown`
- **Data-derived safety limits** - Safety limits are computed from observed data using adaptation factors
  - No hardcoded safety limit values
  - Adaptation factors: RPM (1.3), Speed (1.3), Temp (1.1), Load (1.2), Default (1.25)
  - Limits computed as: observed_max * adaptation_factor
- **Automatic unit detection** - Units (RPM, km/h, °C, %, g/s, V) are automatically guessed based on PID name and value magnitude
- **ECU type detection** - Automatic detection of ECU type from ID patterns
- **Simplified XCPlite parser** - Cleaner parsing logic for the XCPlite/EcuBus-Pro format
- **Fixed virtual interface** - Virtual ECU readings now properly show safety status

#### Fixed
- Virtual ECU safety status display
- XCPlite parser key format handling
- Integer vs hex string key consistency
- ECU type detection heuristics

#### Removed
- Hardcoded SAFETY_LIMITS dictionary
- Fixed config file parsing complexity

### Usage

```bash
# XCPlite with auto-detected ECU type and data-derived safety limits
python3 ecu_reader.py --interface xcplite --logfile <logfile>

# Virtual ECU simulator (unchanged)
python3 ecu_reader.py --interface virtual

# Virtual ECU with safety status
python3 ecu_reader.py --interface virtual
```

### PID Mappings (XCP_SIGNALS)

| Hex | Name | Scale |
|-----|------|-------|
| 0x0C | Engine RPM | round(x / 4) |
| 0x0D | Vehicle Speed | round(x * 3.6 / 256) |
| 0x05 | Coolant Temp | round((x - 40) / 256 + (x & FF) / 256.0) |
| 0x11 | Throttle Position | round(x * 4 / 256) |
| 0x01 | Engine Load | round(x / 2.5) |
| 0x0A | MAF Air Flow | round(x / 100) |
| 0x0B | Throttle Pedal | round(x * 100 / 255) |
| 0x09 | Battery Voltage | round(x / 1000, 2) |
| 0x0F | Accelerator Pedal | round(x * 100 / 255) |
| 0x14 | Ambient Air Temp | round(x - 40) |
| 0x1F | Fuel Tank Level | round(x * 100 / 255) |

### Safety Limits (Data-Derived)

Safety limits are computed from observed data using adaptation factors:
- **RPM**: observed_max * 1.3 (130% of observed max)
- **Speed**: observed_max * 1.3
- **Temperature**: observed_max * 1.1
- **Load**: observed_max * 1.2
- **Default**: observed_max * 1.25

Example: If RPM observed max is 64, the safety limit is 64 * 1.3 = 83.2 RPM

### File Changes

- `ecu_reader.py` - Main script with generalized ECU support and data-derived safety limits
- `README_tracking.md` - This tracking file
- `CHANGELOG.md` - Version history