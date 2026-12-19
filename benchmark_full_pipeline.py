
from time import perf_counter

from can_pipeline import CANPipeline
from ecu_config_manager import ECUConfigManager
from can_frame import CanFrame


def generate_frames(total_frames):

    for index in range(total_frames):

        yield CanFrame(
            timestamp=1000.0 + index * 0.01,
            arbitration_id=0x350,
            data=bytes.fromhex("05 28 84 66 6d 00 00 a2"),
            source="benchmark",
            label="normal"
        )


def run_benchmark():

    print("\nELYNDRA - FULL CAN PIPELINE BENCHMARK")
    print("=" * 60)

    total_frames = 100000

    manager = ECUConfigManager()

    signal_rules = {
        "engine_speed": {
            "min_value": 0,
            "max_value": 8000,
            "stale_after_seconds": 1.0
        },
        "vehicle_speed": {
            "min_value": 0,
            "max_value": 300,
            "stale_after_seconds": 1.0
        }
    }

    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None,
        signal_rules=signal_rules
    )

    pipeline.configure_ecu_profile(
        manager,
        "ELYNDRA_DEFAULT_001"
    )

    print(f"Frames to process: {total_frames}")
    print("Processing full pipeline...")

    start_time = perf_counter()

    processed = sum(
        1 for _ in pipeline.process_frames(
            generate_frames(total_frames)
        )
    )

    end_time = perf_counter()

    total_time = end_time - start_time

    throughput = (
        processed / total_time
        if total_time > 0 else 0
    )

    average_latency = (
        pipeline.total_processing_time_ms
        / pipeline.latency_samples
        if pipeline.latency_samples > 0 else 0
    )

    print("\nBENCHMARK RESULTS")
    print("-" * 45)

    print(f"Expected frames: {total_frames}")
    print(f"Processed frames: {processed}")
    print(f"Processing time: {total_time:.3f} seconds")
    print(f"Throughput: {throughput:.2f} frames/second")
    print(f"Average latency: {average_latency:.6f} ms")
    print(
        f"Maximum latency: "
        f"{pipeline.max_processing_time_ms:.6f} ms"
    )

    print("\nPIPELINE COUNTERS")
    print("-" * 45)

    print(f"Processed: {pipeline.processed_count}")
    print(f"Decoded: {pipeline.decoded_count}")
    print(f"Unknown: {pipeline.unknown_count}")

    print(
        "Quality warnings: "
        f"{pipeline.signal_quality_monitor.total_warnings}"
    )

    if processed == total_frames:
        print("\nFULL PIPELINE BENCHMARK PASSED!")
    else:
        print("\nFULL PIPELINE BENCHMARK FAILED!")


if __name__ == "__main__":
    run_benchmark()
