"""Output naming and input counting helpers."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path


def next_output_path(directory: str | Path = "summaries") -> Path:
    """Return the first unused YYMMDD<N>.jsonl path in directory."""
    directory = Path(directory)
    stem = datetime.now().strftime("%y%m%d")
    n = 1
    while True:
        path = directory / f"{stem}{n}.jsonl"
        if not path.exists():
            return path
        n += 1


def resolve_auto_output(directory: str | Path = "summaries") -> Path:
    """Reuse today's most recent output if present, else create YYMMDD1."""
    directory = Path(directory)
    today = datetime.now().strftime("%y%m%d")
    candidates = sorted(directory.glob(f"{today}*.jsonl"))
    if candidates:
        return candidates[-1]
    return next_output_path(directory)


def count_records(data_path: str | Path = "data/companies.jsonl") -> int:
    path = Path(data_path)
    if not path.is_file():
        return 0
    with path.open(encoding="utf-8") as fh:
        return sum(1 for line in fh if line.strip())
