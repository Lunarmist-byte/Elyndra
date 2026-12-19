# General CAN input support (Member 1)

Member 1 normalizes supported sources into `CanFrame` records. The processing
pipeline is source-independent after that boundary.

## Supported source adapters

- Live CAN interfaces supported by `python-can` (for example, `virtual`,
  `socketcan`, and compatible adapter backends).
- CSV files with configurable timestamp, CAN ID, payload or byte columns.
- HCRL normal and injected-traffic dataset readers.

A new input source can be added by implementing `CANReader.read_frames()` and
yielding `CanFrame` objects. The pipeline does not need to be rewritten for
each source.

## General CSV input

The generic `CSVReader` supports:
- decimal CAN IDs, or hexadecimal IDs prefixed with `0x`;
- payloads represented as space-, comma-, colon-, or hyphen-separated hex
  bytes, including `0x` prefixes per byte;
- compact even-length hexadecimal payloads (for example `05288466`);
- separate byte columns;
- seconds, milliseconds, or microseconds timestamps (selected explicitly);
- optional DLC, extended-ID and label columns;
- row-level rejection counts and reasons.

Example:

```python
from csv_reader import CSVReader
from can_pipeline import CANPipeline

reader = CSVReader(
    "my_can_capture.csv",
    timestamp_column="Time",
    can_id_column="ArbitrationID",
    data_column="Payload",
    dlc_column="Length",
    timestamp_unit="milliseconds",
)

pipeline = CANPipeline(log_path=None)
for result in pipeline.process_frames(reader.read_frames()):
    consume(result)  # Replace with your application output handler.
```

If the source uses different column names, set the matching column arguments.
If timestamps are in a different unit, configure `timestamp_unit` explicitly.
The reader deliberately does not guess timestamp units because a wrong
assumption can silently corrupt timing, rates, and watchdog calculations.

## Format boundaries and limitations

- This implementation models **Classical CAN** frames with payloads up to
  8 bytes. CAN FD (up to 64-byte payloads), LIN, FlexRay, Ethernet, BLF,
  ASC, MDF and proprietary binary formats need dedicated adapters or
  explicit conversion before entering the current `CanFrame` pipeline.
- An arbitrary CSV cannot be interpreted reliably without knowing which
  columns contain timestamp, arbitration ID, payload, and timestamp units.
  Provide that mapping in `CSVReader` arguments.
- Hexadecimal CAN IDs should use a `0x` prefix. Unprefixed IDs are interpreted
  as decimal to avoid ambiguous guesses.
- DBC decoding is meaningful only when the loaded DBC matches the vehicle,
  CAN ID format, payload length, and signal definitions. Unknown frames remain
  available as raw frames.
- The checked-in DBCs are synthetic fixtures, not verified production vehicle
  databases.

## Verify

Install dependencies from the project root:

```bash
python -m pip install -r requirements.txt
```

Run the selected regression suite:

```bash
python run_module1_tests.py
```

Run the focused CSV payload-format test:

```bash
python tests/test_csv_payload_variants.py
```

The selected regression runner is not the same as executing all 52 existing
test scripts. Some dataset-oriented tests require local HCRL data files, which
are intentionally excluded from the source archive.
