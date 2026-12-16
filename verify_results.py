"""Check the three reference tables, ignoring row order and platform line endings."""
import argparse
import csv
from collections import Counter
from pathlib import Path

REFERENCE = Path(__file__).resolve().parent / "reference"


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        return next(reader), Counter(tuple(row) for row in reader)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    for filename in ("overall.csv", "by_pattern.csv", "sensitivity.csv"):
        header, expected = table(REFERENCE / filename)
        actual_header, actual = table(args.run / filename)
        if actual_header != header:
            raise SystemExit(f"{filename}: unexpected columns")
        if expected != actual:
            missing = sum((expected - actual).values())
            extra = sum((actual - expected).values())
            raise SystemExit(f"{filename}: {missing} missing and {extra} unexpected rows")
        print(f"{filename}: all {sum(actual.values())} rows match")


if __name__ == "__main__":
    main()
