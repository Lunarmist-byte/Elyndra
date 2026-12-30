
import csv
from pathlib import Path

from can_frame import CanFrame
from can_logger import CANLogger


def main():

    output_path = Path("logs/logger_test.csv")

    sample_frames = [
        CanFrame(
            timestamp=1.0,
            arbitration_id=0x350,
            data=bytes.fromhex("05 28 84 66 6d 00 00 a2"),
            source="TEST",
            label="R"
        ),
        CanFrame(
            timestamp=1.1,
            arbitration_id=0x2C0,
            data=bytes.fromhex("14 00 00 00 00 00 00 00"),
            source="TEST",
            label="T"
        )
    ]

    logger = CANLogger(str(output_path))

    count = logger.log_frames(sample_frames)

    assert count == 2
    assert output_path.exists()

    with output_path.open(
        "r", newline="", encoding="utf-8"
    ) as file:

        rows = list(csv.DictReader(file))

    assert len(rows) == 2
    assert rows[0]["label"] == "R"
    assert rows[1]["label"] == "T"
    assert rows[0]["can_id"] == "0x350"
    assert rows[1]["can_id"] == "0x2c0"

    print("CAN LOGGER TEST PASSED!")
    print("Frames written:", count)
    print("Output file:", output_path)
    print("Saved labels:", [row["label"] for row in rows])


if __name__ == "__main__":
    main()
