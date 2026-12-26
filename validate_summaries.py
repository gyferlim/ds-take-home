"""Standalone validator for a summaries JSONL file."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from validator import validate_summaries as validate_file


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a summaries JSONL file.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--expected-count", type=int, default=None)
    args = parser.parse_args()

    expected = None
    if args.expected_count is not None:
        # The caller can pass a file of expected IDs via --expected-ids; for the
        # pilot, the expected set is supplied by main.py instead.
        expected = None
    summaries, errors, warnings = validate_file(args.input, expected_ids=expected)
    if args.expected_count is not None and len(summaries) != args.expected_count:
        errors.append(f"expected {args.expected_count} summaries, found {len(summaries)}")

    print(f"File: {args.input}")
    print(f"Summaries: {len(summaries)}")
    if errors:
        print("Errors:")
        for error in errors:
            print(f"  - {error}")
    if warnings:
        print("Warnings:")
        for warning in warnings:
            print(f"  - {warning}")
    if not errors and not warnings:
        print("OK")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
