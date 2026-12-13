
from itertools import islice

from hcrl_attack_reader import HCRLAttackReader


def main():
    dataset_path = "data/DoS_dataset.csv"

    reader = HCRLAttackReader(dataset_path)

    print("\nELYNDRA - HCRL ATTACK READER TEST")
    print("=" * 50)

    frames = list(islice(reader.read_frames(), 5))

    for number, frame in enumerate(frames, start=1):
        print(f"\nFrame {number}")
        print(frame.to_dict())
        print("-" * 50)

    print(f"\nSuccessfully read {len(frames)} frames.")

    assert len(frames) == 5
    assert frames[0].arbitration_id == 0x316
    assert frames[0].dlc == 8

    print("\nHCRL ATTACK READER TEST PASSED!")


if __name__ == "__main__":
    main()
