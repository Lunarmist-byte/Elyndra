
from can_frame import CanFrame
from can_statistics import CANStatistics


def main():

    # Create sample CAN traffic.
    frames = [
        CanFrame(1.0, 0x350, bytes.fromhex("05 28 84 66 6d 00 00 a2")),
        CanFrame(1.1, 0x2C0, bytes.fromhex("14 00 00 00 00 00 00 00")),
        CanFrame(1.2, 0x350, bytes.fromhex("05 28 84 66 6d 00 00 a2")),
        CanFrame(1.3, 0x430, bytes.fromhex("00 00 00 00 00 00 00 00")),
        CanFrame(1.4, 0x350, bytes.fromhex("05 28 84 66 6d 00 00 a2")),
    ]

    statistics = CANStatistics()

    summary = statistics.process(frames)

    print("\nCAN Traffic Statistics\n")
    print("-" * 45)

    for key, value in summary.items():
        print(f"{key}: {value}")

    # Verify expected results.
    assert summary["total_frames"] == 5
    assert summary["unique_can_ids"] == 3
    assert summary["frames_per_can_id"]["0x350"] == 3
    assert abs(summary["duration_seconds"] - 0.4) < 0.000001

    print("\nCAN statistics test PASSED!")


if __name__ == "__main__":
    main()
