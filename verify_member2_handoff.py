
import csv
from pathlib import Path

SOURCE = Path("features")
HANDOFF = Path("member2_handoff/features")

EXPECTED_ROWS = {
    "normal_features.csv": 508,
    "dos_features.csv": 2813,
    "fuzzy_features.csv": 2950,
    "rpm_features.csv": 2436,
    "gear_features.csv": 2433,
}


def count_rows(path):
    with path.open("r", newline="", encoding="utf-8") as file:
        return sum(1 for _ in csv.DictReader(file))


def main():
    print("\nELYNDRA - MEMBER 2 HANDOFF VERIFICATION")
    print("=" * 55)

    all_passed = True

    for filename, expected in EXPECTED_ROWS.items():
        original = SOURCE / filename
        copied = HANDOFF / filename

        if not original.is_file() or not copied.is_file():
            print("FAILED:", filename, "- File missing")
            all_passed = False
            continue

        original_rows = count_rows(original)
        copied_rows = count_rows(copied)

        passed = (
            original_rows == expected
            and copied_rows == expected
        )

        print(f"\n{filename}")
        print("Original rows:", original_rows)
        print("Handoff rows:", copied_rows)
        print("Status:", "PASSED" if passed else "FAILED")

        if not passed:
            all_passed = False

    guide = Path("member2_handoff/FEATURE_DATA_GUIDE.md")
    readme = Path("member2_handoff/HANDOFF_README.md")

    print("\nDocumentation checks:")
    print("Feature guide:", guide.is_file())
    print("Handoff README:", readme.is_file())

    if not guide.is_file() or not readme.is_file():
        all_passed = False

    print("\nTOTAL WINDOWS:", sum(EXPECTED_ROWS.values()))

    if all_passed:
        print("\nALL MEMBER 2 HANDOFF CHECKS PASSED!")
    else:
        print("\nHANDOFF VERIFICATION FAILED!")


if __name__ == "__main__":
    main()
