
from can_frame import CanFrame
from can_feature_extractor import CANFeatureExtractor


def main():

    print("\nELYNDRA - CAN FEATURE EXTRACTION TEST")
    print("=" * 55)

    # Create sample CAN frames with labels.
    sample_frames = [
        CanFrame(1.00, 0x350, bytes.fromhex("05 28 84 66 6d 00 00 a2"), label="R"),
        CanFrame(1.10, 0x2C0, bytes.fromhex("14 00 00 00 00 00 00 00"), label="R"),
        CanFrame(1.20, 0x350, bytes.fromhex("05 29 84 66 6d 00 00 a2"), label="T"),
        CanFrame(1.30, 0x430, bytes.fromhex("00 00 00 00 00 00 00 00"), label="R"),
        CanFrame(2.00, 0x350, bytes.fromhex("05 30 84 66 6d 00 00 a2"), label="T"),
        CanFrame(2.20, 0x2C0, bytes.fromhex("14 00 00 00 00 00 00 00"), label="R"),
    ]

    extractor = CANFeatureExtractor(window_seconds=1.0)

    features = list(extractor.extract(sample_frames))

    for number, feature in enumerate(features, start=1):

        print(f"\nTIME WINDOW {number}")
        print("-" * 40)

        for key, value in feature.items():
            print(f"{key}: {value}")

    # Basic checks.
    assert len(features) == 2

    assert features[0]["total_frames"] == 4
    assert features[0]["unique_can_ids"] == 3
    assert features[0]["normal_frames"] == 3
    assert features[0]["attack_frames"] == 1
    assert features[0]["window_label"] == "mixed"

    assert features[1]["total_frames"] == 2
    assert features[1]["normal_frames"] == 1
    assert features[1]["attack_frames"] == 1
    assert features[1]["window_label"] == "mixed"

    assert features[0]["unlabeled_frames"] == 0
    assert features[1]["unlabeled_frames"] == 0

    print("\nCAN FEATURE EXTRACTION TEST PASSED!")


if __name__ == "__main__":
    main()
