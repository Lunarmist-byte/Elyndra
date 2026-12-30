import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


import csv
from collections import Counter

file_path = ROOT / "data" / "DoS_dataset.csv"

column_counts = Counter()
invalid_examples = []

with open(file_path, "r", newline="", encoding="utf-8-sig") as file:

    reader = csv.reader(file)

    for line_number, row in enumerate(reader, start=1):

        column_counts[len(row)] += 1

        if len(row) != 12 and len(invalid_examples) < 10:
            invalid_examples.append((line_number, row))

print("\nELYNDRA - ATTACK CSV FORMAT INSPECTION")
print("=" * 55)

print("\nCOLUMN COUNT DISTRIBUTION")

for count, frequency in sorted(column_counts.items()):
    print(f"{count} columns: {frequency:,} rows")

print("\nFIRST 10 ROWS WITH UNEXPECTED COLUMN COUNTS")

for line_number, row in invalid_examples:
    print(f"\nLine {line_number}")
    print("Column count:", len(row))
    print("Content:", row)

print("\nINSPECTION COMPLETED!")
