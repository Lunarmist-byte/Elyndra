
from hcrl_reader import HCRLReader
from hcrl_attack_reader import HCRLAttackReader


DATASETS = [
    ("Normal", HCRLReader, "data/normal_run_data.txt"),
    ("DoS", HCRLAttackReader, "data/DoS_dataset.csv"),
    ("Fuzzy", HCRLAttackReader, "data/Fuzzy_dataset.csv"),
    ("RPM", HCRLAttackReader, "data/RPM_dataset.csv"),
    ("Gear", HCRLAttackReader, "data/gear_dataset.csv"),
]


def inspect_dataset(name, reader_class, path):

    print(f"\n{name} DATASET")
    print("-" * 50)

    reader = reader_class(path)

    previous_timestamp = None
    backward_count = 0
    total_frames = 0
    first_timestamps = []

    for frame in reader.read_frames():

        timestamp = frame.timestamp
        total_frames += 1

        if len(first_timestamps) < 10:
            first_timestamps.append(timestamp)

        if (
            previous_timestamp is not None
            and timestamp < previous_timestamp
        ):
            backward_count += 1

        previous_timestamp = timestamp

    print("First 10 timestamps:")
    for timestamp in first_timestamps:
        print(timestamp)

    print(f"Total frames: {total_frames}")
    print(f"Backward timestamp transitions: {backward_count}")


def main():

    print("ELYNDRA - ORIGINAL DATASET TIMESTAMP INSPECTION")
    print("=" * 60)

    for name, reader_class, path in DATASETS:
        inspect_dataset(name, reader_class, path)

    print("\nTIMESTAMP INSPECTION COMPLETED!")


if __name__ == "__main__":
    main()
