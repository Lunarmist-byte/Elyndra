
import csv
import tempfile
from pathlib import Path

from csv_reader import CSVReader


def write_csv(path, headers, rows):

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        writer.writerows(rows)


def run_test(name, reader):

    print("\nTEST:", name)
    print("-" * 55)

    frames = list(reader.read_frames())

    print("Parsed frames:", len(frames))
    print("Quality report:", reader.get_quality_report())

    for frame in frames:
        print("Frame:", frame.to_dict())

    return frames


def main():

    print("ELYNDRA - CSV GENERALIZATION TEST")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as temp_dir:

        folder = Path(temp_dir)

        # TEST 1: Combined hexadecimal payload,
        # hexadecimal CAN ID and seconds timestamp.

        file1 = folder / "combined_hex.csv"

        write_csv(
            file1,
            ["timestamp", "can_id", "dlc", "data"],
            [
                ["1000.0", "0x350", "4", "05 28 84 66"],
                ["1000.1", "0x2C0", "4", "14 00 00 00"],
            ],
        )

        frames1 = run_test(
            "Combined payload and hexadecimal IDs",
            CSVReader(str(file1)),
        )

        assert len(frames1) == 2
        assert frames1[0].arbitration_id == 0x350

        # TEST 2: Decimal CAN ID and millisecond timestamp.

        file2 = folder / "decimal_id.csv"

        write_csv(
            file2,
            ["Time", "ID", "Payload"],
            [
                ["1000", "848", "05 28 84 66"],
            ],
        )

        frames2 = run_test(
            "Decimal CAN ID and milliseconds",
            CSVReader(
                str(file2),
                timestamp_column="Time",
                can_id_column="ID",
                data_column="Payload",
                dlc_column=None,
                timestamp_unit="milliseconds",
            ),
        )

        assert len(frames2) == 1
        assert frames2[0].arbitration_id == 848
        assert frames2[0].timestamp == 1.0

        # TEST 3: Separate byte columns,
        # label and extended-ID flag.

        file3 = folder / "separate_bytes.csv"

        write_csv(
            file3,
            [
                "Timestamp", "ID", "DLC",
                "Byte0", "Byte1", "Byte2", "Byte3",
                "Label", "Extended",
            ],
            [
                [
                    "2000", "0x18FF50E5", "4",
                    "05", "28", "84", "66",
                    "T", "True",
                ],
            ],
        )

        frames3 = run_test(
            "Separate bytes, label and extended CAN ID",
            CSVReader(
                str(file3),
                timestamp_column="Timestamp",
                can_id_column="ID",
                data_column=None,
                dlc_column="DLC",
                timestamp_unit="microseconds",
                extended_id_column="Extended",
                label_column="Label",
                byte_columns=[
                    "Byte0", "Byte1", "Byte2", "Byte3"
                ],
            ),
        )

        assert len(frames3) == 1
        assert frames3[0].timestamp == 0.002
        assert frames3[0].is_extended_id is True
        assert frames3[0].label == "T"

        # TEST 4: Malformed row should be skipped,
        # while valid rows should still be parsed.

        file4 = folder / "malformed_rows.csv"

        write_csv(
            file4,
            ["timestamp", "can_id", "dlc", "data"],
            [
                ["3000", "0x350", "4", "05 28 84 66"],
                ["invalid", "0x350", "4", "05 28 84 66"],
                ["3000.2", "0x2C0", "4", "14 00 00 00"],
                ["3000.3", "0x350", "4", "GG 28 84 66"],
            ],
        )

        reader4 = CSVReader(str(file4))

        frames4 = run_test(
            "Malformed rows and error handling",
            reader4,
        )

        assert len(frames4) == 2
        assert reader4.skipped_rows == 2

        print("\nFINAL TEST SUMMARY")
        print("=" * 60)
        print("Combined payload test: PASSED")
        print("Decimal ID and timestamp test: PASSED")
        print("Separate byte columns test: PASSED")
        print("Extended ID and label test: PASSED")
        print("Malformed row handling test: PASSED")

        print("\nALL CSV GENERALIZATION TESTS PASSED!")


if __name__ == "__main__":
    main()
