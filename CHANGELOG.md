# Changelog

## [3.1] - 2026-12-11
### Added
- Full ECU type generalization - auto-detect ECU type from ID patterns
- Data-derived safety limits - limits computed from observed data using adaptation factors
- No hardcoded safety limit values
- Automatic unit detection (RPM, km/h, °C, %, g/s, V)
- ECU type detection heuristics (xcp_ecu, modern_ecu, generic_ecu, etc.)
- Simplified XCPlite parser with cleaner logic
- Fixed virtual ECU safety status display
- Integer key consistency throughout the codebase

### Changed
- Safety limits now data-derived instead of hardcoded
- Adaptation factors: rpm=1.3, speed=1.3, temp=1.1, load=1.2, default=1.25
- Improved ECU type detection heuristics
- Fixed key format consistency (integer vs hex string keys)

### Fixed
- Virtual ECU safety status display
- XCPlite parser key format handling
- Integer vs hex string key consistency across all functions

## [3.0] - 2026-12-11
### Added
- XCPlite/EcuBus-Pro interface support
- 13+ ISI/multi-ECU PID variants beyond standard OBD-II
- `--logfile` argument for XCPlite interface
- Enhanced `print_report()` with live sensor readings and safety status

### Fixed
- Virtual interface DTC byte conversion
- XCPlite parser timestamp extraction
- PID decode function index lookups

### Removed
- Hardcoded safety limits (moved to data-derived approach)

## [1.0] - Initial release
- Virtual ECU simulator
- SocketCAN interface
- Standard OBD-II PID definitions (0x01-0x41)
- Basic DTC decoding