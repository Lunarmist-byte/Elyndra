# ecu_reader.py - Tracking Readme

## Version 2.0 - XCPlite/EcuBus-Pro Support

### Changes from V1.0

#### Added
- **XCPlite/EcuBus-Pro interface support** - Parse Vector XCPlite log format
  - Format: `Timestamp: <sec>.<nsec>  ID: <hex>  000  DLC: 8  <8 bytes hex>`
  - `--interface xcplite --logfile <path>` arguments
- **13+ ISI/multi-ECU PID variants** beyond standard OBD-II:
  - 0x01 Engine Load, 0x05, 0x09 Battery Voltage, 0x0A MAF Air Flow
  - 0x0B Throttle Pedal, 0x14 Ambient Air Temp, 0x1F Fuel Tank Level
  - Plus: 0x0C RPM, 0x0D Vehicle Speed, 0x05 Coolant Temp, 0x11 Throttle Position
- **Enhanced `print_report()`** - Displays live sensor readings with proper names
- **`--logfile` argument** - Path to XCPlite log file (optional, searches defaults)

#### Fixed
- Virtual interface DTC byte conversion using `struct.pack('>H', dtc)`
- XCPlite parser timestamp extraction from `parts[1]`
- PID decode function index-based lookups

#### Removed
- None

### Usage

```bash
# XCPlite with sample log file
python3 ecu_reader.py --interface xcplite --logfile ecu_log.txt

# XCPlite with default log file search
python3 ecu_reader.py --interface xcplite

# Virtual ECU simulator (unchanged)
python3 ecu_reader.py --interface virtual
```

### Data Format

Expected XCPlite/EcuBus-Pro log line:
```
Timestamp: 1479121435.925684        ID: 0440    000    DLC: 8    ff 00 00 00 ff 6f 08 00
```

### PID Mappings (XCP_SIGNALS)

| Hex | Name                    | Scale              |
|-----|-------------------------|--------------------|
| 0x0C| Engine RPM (rpm)        | round(x / 4)       |
| 0x0D| Vehicle Speed (km/h)    | round(x * 3.6 / 256) |
| 0x05| Coolant Temp (°C)       | round((x-40)/256 + (x&FF)/256.0) |
| 0x11| Throttle Position (%)   | round(x * 4 / 256) |
| 0x01| Engine Load (%)         | round(x / 2.5)     |
| 0x0A| MAF Air Flow (g/s)      | round(x / 100)     |
| 0x0B| Throttle Pedal (%)      | round(x * 100 / 255) |
| 0x09| Battery Voltage (V)     | round(x / 1000, 2) |
| 0x0F| Accelerator Pedal (%)   | round(x * 100 / 255) |
| 0x14| Ambient Air Temp (°C)   | round(x - 40)      |
| 0x1F| Fuel Tank Level (%)     | round(x * 100 / 255) |

### File Changes

- `ecu_reader.py` - Main script with XCPlite support added
- `README_tracking.md` - This tracking file