# Changelog

## [2.0] - 2026-12-11
### Added
- XCPlite/EcuBus-Pro interface support
  - Parse Vector XCPlite log format: `Timestamp: <sec>.<nsec>  ID: <hex>  000  DLC: 8  <8 bytes hex>`
  - `--interface xcplite --logfile <path>` arguments
- 13+ ISI/multi-ECU PID variants beyond standard OBD-II
- Enhanced `print_report()` with live sensor readings
- `--logfile` optional argument (defaults search)

### Fixed
- Virtual interface DTC byte conversion
- XCPlite parser timestamp extraction
- PID decode function index lookups

### Changed
- Added version string: 2.0
- Improved signal name mapping in reports

## [1.0] - Initial release
- Virtual ECU simulator
- SocketCAN interface
- Standard OBD-II PID definitions (0x01-0x41)
- Basic DTC decoding