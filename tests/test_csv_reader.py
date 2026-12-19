
import csv
from pathlib import Path

from csv_reader import CSVReader


def main():
    sample_file = Path("logs/sample_can.csv")

    sample_file.parent.mkdir(parents=True, exist_ok=True)

    # Create a small sample CSV file.
    with sample_file.open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerow(["timestamp", "can_id", "dlc", "data"])

        writer.writerow([
            1000.25, "0x350", 8,
            "05 28 84 66 6d 00 00 a2"
        ])

        writer.writerow([
            1000.50, "0x2c0", 8,
            "14 00 00 00 00 00 00 00"
        ])

    # Read the sample CSV.
    reader = CSVReader(
        file_path=str(sample_file),
        timestamp_column="timestamp",
        can_id_column="can_id",
        data_column="data",
        dlc_column="dlc",
        timestamp_unit="milliseconds",
    )

    print("\nReading CSV CAN frames...\n")

    count = 0

    for count, frame in enumerate(reader.read_frames(), start=1):
        print(f"Frame {count}")
        print(frame.to_dict())
        print("-" * 50)

    print(f"\nSuccessfully read {count} CAN frames.")


if __name__ == "__main__":
    main()
