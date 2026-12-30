# DBC validation against the attack-free recording (normal_run_data)

## sample_vehicle.dbc

| message | signal | ID | frames | verdict | decoded range |
|---|---|---|---|---|---|
| EngineData | EngineSpeed | 0x350 | 50661 | constant (2561.25 rpm) for the whole recording: not a live signal | min 2561.25 / median 2561.25 / max 2561.25 rpm |
| EngineData | VehicleSpeed | 0x350 | 50661 | few distinct values with large jumps: counter / ID-cycled field, not a physical signal | min 4 / median 132 / max 244 km/h |

## second_vehicle.dbc

| message | signal | ID | frames | verdict | decoded range |
|---|---|---|---|---|---|
| VehicleStatus | BatteryVoltage | 0x200 | 0 | message ID never appears on the bus |  |
| VehicleStatus | EngineTemperature | 0x200 | 0 | message ID never appears on the bus |  |

