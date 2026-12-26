"""Check a summary file against the selected company range.

Usage:
  python scripts/check_summaries.py <summary.jsonl> <start_index> <limit>

Prints coverage, missing/extra registration numbers, word counts and
summaries over 250 words. Exit 0 on success, 1 if coverage is incomplete
or an expected ID is missing.
"""

import json
import pathlib
import sys


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__.strip())
        return 2

    summary_path = pathlib.Path(sys.argv[1])
    start = int(sys.argv[2])
    limit = int(sys.argv[3])
    data_path = pathlib.Path("data/companies.jsonl")

    records = [json.loads(line) for line in data_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    expected_ids = [record["registrationNumber"] for record in records[start : start + limit]]

    rows = [json.loads(line) for line in summary_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    actual_ids = [row["registrationNumber"] for row in rows]
    actual_set = set(actual_ids)
    expected_set = set(expected_ids)
    duplicates = len(actual_ids) != len(actual_set)

    print(f"file: {summary_path}")
    print(f"count: {len(rows)} (expected {limit})")
    print(f"unique: {len(actual_set)} (duplicates: {duplicates})")
    print(f"missing: {', '.join(sorted(expected_set - actual_set)) or 'none'}")
    print(f"extra: {', '.join(sorted(actual_set - expected_set)) or 'none'}")
    print(f"words: min={min(len(r['summary'].split()) for r in rows)} max={max(len(r['summary'].split()) for r in rows)}")

    over = [(row["registrationNumber"], len(row["summary"].split())) for row in rows if len(row["summary"].split()) > 250]
    if over:
        print("over 250:")
        for reg, words in over:
            print(f"  {reg}: {words}")
    else:
        print("over 250: none")

    missing_rating = []
    for row in rows:
        if "Rating:" not in row["summary"]:
            missing_rating.append(row["registrationNumber"])
    print(f"missing Rating: line: {', '.join(missing_rating) or 'none'}")

    if len(rows) != limit or duplicates or missing_rating or over:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
