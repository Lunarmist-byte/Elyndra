
from hcrl_attack_reader import HCRLAttackReader
from can_feature_extractor import CANFeatureExtractor


DATASETS = [
    "data/DoS_dataset.csv",
    "data/Fuzzy_dataset.csv",
    "data/RPM_dataset.csv",
    "data/gear_dataset.csv",
]


def main():

    print("\nELYNDRA - ATTACK CAN FEATURE ANALYSIS")
    print("=" * 65)

    for dataset_path in DATASETS:

        print(f"\nDataset: {dataset_path}")
        print("-" * 55)

        reader = HCRLAttackReader(dataset_path)

        extractor = CANFeatureExtractor(
            window_seconds=1.0
        )

        total_windows = 0
        total_frames = 0

        total_normal = 0
        total_attack = 0
        total_unlabeled = 0

        window_label_counts = {
            "normal": 0,
            "attack": 0,
            "mixed": 0,
            "unlabeled": 0
        }

        for feature in extractor.extract(reader.read_frames()):

            total_windows += 1
            total_frames += feature["total_frames"]

            total_normal += feature["normal_frames"]
            total_attack += feature["attack_frames"]
            total_unlabeled += feature["unlabeled_frames"]

            window_label = feature["window_label"]
            window_label_counts[window_label] += 1

            if total_windows <= 5:

                print(f"\nWindow {total_windows}")
                print("Start:", feature["window_start"])
                print("End:", feature["window_end"])
                print("Total frames:", feature["total_frames"])
                print("Normal frames:", feature["normal_frames"])
                print("Attack frames:", feature["attack_frames"])
                print("Unlabeled frames:", feature["unlabeled_frames"])
                print("Window label:", feature["window_label"])
                print("Unique CAN IDs:", feature["unique_can_ids"])
                print(
                    "Out-of-order:",
                    feature["out_of_order_timestamps"]
                )

        print("\nDataset Feature Summary")
        print("-" * 40)

        print("Total windows:", total_windows)
        print("Total frames:", total_frames)

        print("\nFrame Label Summary")
        print("Normal frames:", total_normal)
        print("Attack frames:", total_attack)
        print("Unlabeled frames:", total_unlabeled)

        print("\nWindow Label Summary")

        for label, count in window_label_counts.items():
            print(f"{label}: {count}")

        print("\nReader Data Quality")
        print(reader.get_summary())

        # Verify that every parsed frame received a recognized label.
        assert total_normal + total_attack + total_unlabeled == total_frames

        assert total_unlabeled == 0, (
            f"Unexpected unlabeled frames in {dataset_path}"
        )

        reader_summary = reader.get_summary()

        assert total_frames == reader_summary["parsed_frames"], (
            f"Frame count mismatch in {dataset_path}"
        )

    print("\nALL ATTACK FEATURE ANALYSES COMPLETED!")
    print("LABEL PRESERVATION VERIFIED!")


if __name__ == "__main__":
    main()
