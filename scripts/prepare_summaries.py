"""Prepare a summary file: keep selected IDs, order them like the data, and optionally drop >250-word rows.

Usage:
  python scripts/prepare_summaries.py <input.jsonl> <start_index> <limit> <output.jsonl> [--drop-over-250]
"""

import json
import pathlib
import sys


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 4:
        print(__doc__.strip())
        return 2
    drop_over_250 = "--drop-over-250" in sys.argv[1:]
    input_path, start_s, limit_s, output_path = args
    start, limit = int(start_s), int(limit_s)

    data_path = pathlib.Path("data/companies.jsonl")
    records = [json.loads(line) for line in data_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    expected_ids = [record["registrationNumber"] for record in records[start : start + limit]]

    rows = [json.loads(line) for line in pathlib.Path(input_path).read_text(encoding="utf-8").splitlines() if line.strip()]
    by_id = {}
    for row in rows:
        by_id[row["registrationNumber"]] = row

    missing = [reg for reg in expected_ids if reg not in by_id]
    if missing:
        print(f"missing {len(missing)}: {', '.join(missing)}")
        return 1

    kept = [by_id[reg] for reg in expected_ids]
    if drop_over_250:
        kept = [row for row in kept if len(row["summary"].split()) <= 250]
        dropped = [row["registrationNumber"] for row in by_id.values() if len(row["summary"].split()) > 250]
    else:
        dropped = []

    out = pathlib.Path(output_path)
    out.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in kept), encoding="utf-8")
    print(f"kept {len(kept)}, dropped {len(dropped)}: {', '.join(dropped) or 'none'}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
