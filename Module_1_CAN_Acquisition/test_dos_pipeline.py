
from pathlib import Path

from hcrl_attack_reader import HCRLAttackReader
from can_pipeline import CANPipeline


def main():

    print("\nELYNDRA - DOS DATASET PIPELINE TEST")
    print("=" * 50)

    data_path = Path("data/DoS_dataset.csv")

    if not data_path.exists():
        raise FileNotFoundError(data_path)

    reader = HCRLAttackReader(data_path)

    # No output log: avoid creating another enormous CSV file.
    pipeline = CANPipeline(
        dbc_path=None,
        log_path=None,
    )

    processed_count = 0

    for _ in pipeline.process_frames(reader.read_frames()):
        processed_count += 1

        if processed_count % 500000 == 0:
            print("Frames processed:", processed_count)

    print("\nPIPELINE SUMMARY")
    print(pipeline.get_summary())

    print("\nREADER SUMMARY")
    print(reader.get_summary())

    print("\nFINAL RESULT")
    print("Frames processed:", processed_count)
    print("Output logging: Disabled")

    print("\nDOS DATASET PIPELINE TEST COMPLETED!")


if __name__ == "__main__":
    main()
