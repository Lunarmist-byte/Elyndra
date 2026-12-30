# Elyndra – CAN Pipeline Performance Report

## 1. Test Environment
- Processing mode: Offline CAN dataset
- Dataset: HCRL Normal CAN Dataset
- Total frames: 988,871
- DBC: Not configured
- Output logging: Disabled

## 2. Performance Results

- Total processing time: 9.081 seconds
- Processing throughput: 108,889.24 frames/second
- Average processing latency: 0.0022317 ms
- Maximum processing latency: 0.5329 ms

## 3. Validation Results

- Total frames: 988,871
- Valid frames: 988,871
- Invalid frames: 0
- Duplicate warnings: 0
- Out-of-order warnings: 0

## 4. Conclusion

The CAN processing pipeline successfully processed
988,871 frames from the HCRL normal dataset.

The preliminary offline benchmark demonstrated
a throughput of approximately 108,889 frames per second.

All frames passed structural validation.

These measurements represent offline software
processing performance and do not establish
real-time hardware performance.