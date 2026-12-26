"""Merge summary files, keep the latest row per registration number, and order by data.

Usage:
  python scripts/merge_summaries.py <output.jsonl> <start_index> <limit> <input>.jsonl [<input>.jsonl ...]
"""

import json
import pathlib
import sys


def main() -> int:
    if len(sys.argv) < 5:
        print(__doc__.strip())
        return 2
    output_path = pathlib.Path(sys.argv[1])
    start, limit = int(sys.argv[2]), int(sys.argv[3])
    input_paths = [pathlib.Path(p) for p in sys.argv[4:]]

    data_path = pathlib.Path("data/companies.jsonl")
    records = [json.loads(line) for line in data_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    expected_ids = [record["registrationNumber"] for record in records[start : start + limit]]

    merged: dict[str, dict] = {}
    for path in input_paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                merged[row["registrationNumber"]] = row

    missing = [reg for reg in expected_ids if reg not in merged]
    extra = sorted(set(merged) - set(expected_ids))
    if missing or extra:
        print(f"missing: {', '.join(missing) or 'none'}")
        print(f"extra: {', '.join(extra) or 'none'}")
        return 1

    rows = [merged[reg] for reg in expected_ids]
    output_path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    print(f"merged {len(rows)} rows from {len(input_paths)} input(s) -> {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
