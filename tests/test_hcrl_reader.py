
from itertools import islice
from hcrl_reader import HCRLReader

DATASET_PATH = "data/normal_run_data.txt"


def main():

    reader = HCRLReader(DATASET_PATH)

    print("\nELYNDRA - HCRL DATA QUALITY TEST")
    print("=" * 50)

    frames = list(islice(reader.read_frames(), 5))

    print("\nFirst 5 CAN frames:")
    for number, frame in enumerate(frames, start=1):
        print(f"Frame {number}: {frame.to_dict()}")

    # Read the complete dataset to calculate accurate totals.
    for _ in reader.read_frames():
        pass

    summary = reader.get_summary()

    print("\nDATA QUALITY SUMMARY")
    print("-" * 50)

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nHCRL DATA QUALITY TEST COMPLETED!")


if __name__ == "__main__":
    main()
