"""Report evaluation warnings for the final summary rows from raw response folders.

Usage:
  python scripts/raw_warning_counts.py <summary.jsonl>
"""

import json
import pathlib
import sys


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip())
        return 2
    summary_path = pathlib.Path(sys.argv[1])
    rows = [json.loads(line) for line in summary_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = {row["registrationNumber"] for row in rows}

    raw_root = pathlib.Path("runs")
    # Later sources override earlier ones, so the regenerated/merged raw rows win.
    raw_dirs = [
        raw_root / "raw_rated20",
        raw_root / "raw" / "2612261",
        raw_root / "raw" / "tmp2612261",
        raw_root / "raw" / "tmp_syn640",
        raw_root / "raw" / summary_path.stem,
    ]
    raw_dirs = [path for path in raw_dirs if path.exists()]
    warnings_by_id: dict[str, list[str]] = {}
    for raw_dir in raw_dirs:
        for raw_file in raw_dir.rglob("*.json"):
            try:
                data = json.loads(raw_file.read_text(encoding="utf-8"))
            except Exception:
                continue
            reg = data.get("registrationNumber")
            if not reg or reg not in ids:
                continue
            evaluation = data.get("evaluation") or {}
            warnings = evaluation.get("warnings") or []
            if warnings:
                warnings_by_id[reg] = list(warnings)
            elif reg in warnings_by_id:
                # A later clean raw row replaces an older warning row.
                warnings_by_id.pop(reg, None)

    print(f"summary: {summary_path} ({len(rows)} rows)")
    print(f"rows with warnings: {len(warnings_by_id)}")
    total = 0
    for reg in sorted(ids):
        warns = warnings_by_id.get(reg, [])
        total += len(warns)
        print(f"{reg}: {len(warns)} warnings")
        for warn in warns[:3]:
            print(f"  - {warn}")
    print(f"total warnings: {total}")
    missing = sorted(ids - set(warnings_by_id))
    print(f"ids with no raw warnings: {', '.join(missing) or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
