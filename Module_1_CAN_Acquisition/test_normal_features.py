
from hcrl_reader import HCRLReader
from can_feature_extractor import CANFeatureExtractor


def main():

    print("\nELYNDRA - NORMAL CAN FEATURE ANALYSIS")
    print("=" * 60)

    reader = HCRLReader("data/normal_run_data.txt")

    extractor = CANFeatureExtractor(
        window_seconds=1.0
    )

    total_windows = 0
    total_frames = 0

    for feature in extractor.extract(reader.read_frames()):

        total_windows += 1
        total_frames += feature["total_frames"]

        if total_windows <= 5:

            print(f"\nWindow {total_windows}")
            print("-" * 40)

            print("Start:", feature["window_start"])
            print("End:", feature["window_end"])
            print("Total frames:", feature["total_frames"])
            print("Unique CAN IDs:", feature["unique_can_ids"])
            print("Out-of-order:", feature["out_of_order_timestamps"])

    print("\nNORMAL DATASET FEATURE SUMMARY")
    print("=" * 60)

    print("Total windows:", total_windows)
    print("Total frames:", total_frames)

    print("\nNORMAL FEATURE ANALYSIS COMPLETED!")


if __name__ == "__main__":
    main()
