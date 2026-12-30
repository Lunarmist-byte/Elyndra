
from hcrl_attack_reader import HCRLAttackReader

DATASETS = [
    "data/DoS_dataset.csv",
    "data/Fuzzy_dataset.csv",
    "data/RPM_dataset.csv",
    "data/gear_dataset.csv",
]


def main():

    print("\nELYNDRA - ATTACK DATA QUALITY REPORT")
    print("=" * 60)

    for dataset_path in DATASETS:

        print(f"\nDataset: {dataset_path}")
        print("-" * 60)

        reader = HCRLAttackReader(dataset_path)

        # Read the complete dataset.
        for _ in reader.read_frames():
            pass

        summary = reader.get_summary()

        print("Total rows:", summary["total_rows"])
        print("Parsed frames:", summary["parsed_frames"])
        print("Skipped rows:", summary["skipped_rows"])

        print("Skip reasons:", summary["skip_reasons"])
        print("Label counts:", summary["label_counts"])

        if summary["total_rows"] > 0:
            success_rate = (
                summary["parsed_frames"]
                / summary["total_rows"]
            ) * 100

            print(f"Parsing success rate: {success_rate:.4f}%")

    print("\nALL ATTACK DATA QUALITY TESTS COMPLETED!")


if __name__ == "__main__":
    main()
