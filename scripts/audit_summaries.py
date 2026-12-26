"""Audit a summaries file against the input companies and the evaluation rubric.

Usage:
  python scripts/audit_summaries.py <summary.jsonl> [--start 0] [--limit 50]
                                   [--data data/companies.jsonl] [--json]

The script checks coverage, uniqueness, non-empty summaries, the four required
sections/ratings, the 250-word hard cap, and evaluates each summary against the
deterministic company facts. Money/percentage "not in facts" messages are soft
warnings (often derived figures the narrow fact list omits), while coverage,
format, rating-count and word-cap problems are hard failures.

Exit 0 when there are no hard failures; exit 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from company_analysis import analyze_company
from evaluator import evaluate_summary
from financial_analysis import analyze_financials
from loader import load_jsonl
from validator import validate_company, validate_summaries

FINANCIAL_RATING = re.compile(
    r"Rating:\s*[ABCD]\s*\((?:Healthy|Okay|Marginal|Bad)\)", re.I
)
LITIGATION_RATING = re.compile(r"Rating:\s*(?:None|Yes:\s*\d+)", re.I)
CONCERN_RATING = re.compile(r"Rating:\s*(?:require|insignificant)", re.I)


def _section(text: str, heading: str) -> str:
    pattern = re.compile(rf"\*\*{re.escape(heading)}\*\*(.*?)(?=\n\*\*|\Z)", re.S | re.I)
    match = pattern.search(text)
    return match.group(1) if match else ""


def _bullet_count(text: str) -> int:
    return len(re.findall(r"^\s*(?:[-*•]\s+|\d+[.)]\s+)", text, re.M))


def _format_issues(reg: str, summary: str) -> list[str]:
    sections = {
        heading: _section(summary, heading)
        for heading in (
            "Business and control",
            "Financial performance",
            "Litigation",
            "Concerns and further investigation",
        )
    }
    counts = [_bullet_count(body) for body in sections.values()]
    issues: list[str] = []
    if not 2 <= counts[0] <= 4:
        issues.append(f"{reg}: Business and control has {counts[0]} bullets (expected 2-4)")
    if not 2 <= counts[1] <= 4:
        issues.append(f"{reg}: Financial performance has {counts[1]} bullets (expected 2-4)")
    if not 1 <= counts[2] <= 4:
        issues.append(f"{reg}: Litigation has {counts[2]} bullets (expected 1-4)")
    if not 1 <= counts[3] <= 4:
        issues.append(f"{reg}: Concerns has {counts[3]} bullets (expected 1-4)")
    words = len(summary.split())
    if words < 120:
        issues.append(f"{reg}: {words} words is below the 120-word target")
    if words > 250:
        issues.append(f"{reg}: {words} words exceeds the 250-word hard cap")
    return issues


def _hard_failures(
    reg: str,
    summary: str,
    evaluation: dict[str, Any],
    errors: list[str],
    warnings: list[str],
) -> list[str]:
    if not summary.strip():
        return [f"{reg}: empty summary"]
    errors.extend(_format_issues(reg, summary))
    if "Rating:" not in summary:
        errors.append(f"{reg}: missing Rating: line")
    if not FINANCIAL_RATING.search(_section(summary, "Financial performance")):
        errors.append(f"{reg}: missing valid financial A-D rating line")
    if not LITIGATION_RATING.search(_section(summary, "Litigation")):
        errors.append(f"{reg}: missing litigation rating line")
    if not CONCERN_RATING.search(_section(summary, "Concerns and further investigation")):
        errors.append(f"{reg}: missing concerns rating line")
    for warning in warnings:
        if warning.startswith("Financial performance is missing"):
            errors.append(f"{reg}: {warning}")
        elif warning.startswith("Litigation is missing") or "does not match the facts total" in warning:
            errors.append(f"{reg}: {warning}")
        elif warning.startswith("Concerns section is missing"):
            errors.append(f"{reg}: {warning}")
        elif "outside the 80-250 acceptable band" in warning:
            errors.append(f"{reg}: {warning}")
    return errors


def audit(
    summary_path: str | Path,
    data_path: str | Path = "data/companies.jsonl",
    start: int = 0,
    limit: int | None = None,
) -> dict[str, Any]:
    records = load_jsonl(data_path)
    selected = records[start :] if limit is None else records[start : start + limit]
    expected_ids = [record["registrationNumber"] for record in selected]
    input_errors: list[str] = []
    for index, record in enumerate(selected, start=start + 1):
        input_errors.extend(f"record {index}: {error}" for error in validate_company(record, index))
    summaries, errors, warnings = validate_summaries(summary_path, expected_ids=expected_ids)

    rows: list[dict[str, Any]] = []
    for record in selected:
        reg = record["registrationNumber"]
        summary = summaries.get(reg, "")
        if not summary.strip():
            rows.append(
                {
                    "registrationNumber": reg,
                    "companyName": (record.get("profile") or {}).get("companyName", ""),
                    "word_count": 0,
                    "errors": [f"{reg}: missing summary"],
                    "warnings": [],
                    "hard_failures": [f"{reg}: missing summary"],
                }
            )
            continue
        fin = analyze_financials(record)
        facts = analyze_company(record, fin)
        evaluation = evaluate_summary(facts, summary)
        row_warnings = list(evaluation["warnings"])
        hard = _hard_failures(reg, summary, evaluation, [], row_warnings)
        rows.append(
            {
                "registrationNumber": reg,
                "companyName": (record.get("profile") or {}).get("companyName", ""),
                "word_count": evaluation["word_count"],
                "errors": [],
                "warnings": row_warnings,
                "hard_failures": hard,
            }
        )

    all_errors = [message for row in rows for message in row["errors"]]
    all_warnings = [message for row in rows for message in row["warnings"]]
    hard_failures = [message for row in rows for message in row["hard_failures"]] + input_errors
    word_counts = [row["word_count"] for row in rows if row["word_count"]]
    return {
        "file": str(summary_path),
        "expected": len(expected_ids),
        "found": len(summaries),
        "duplicates": len(summaries) != len(set(summaries)),
        "missing": sorted(set(expected_ids) - set(summaries)),
        "extra": sorted(set(summaries) - set(expected_ids)),
        "input_errors": input_errors,
        "word_min": min(word_counts) if word_counts else None,
        "word_max": max(word_counts) if word_counts else None,
        "rows_with_warnings": sum(1 for row in rows if row["warnings"]),
        "rows_with_hard_failures": sum(1 for row in rows if row["hard_failures"]),
        "hard_failures": hard_failures,
        "warning_count": len(all_warnings),
        "error_count": len(all_errors),
        "rows": rows,
    }


def _print_report(report: dict[str, Any]) -> None:
    print(f"File: {report['file']}")
    print(f"Coverage: {report['found']}/{report['expected']} unique; "
          f"missing={len(report['missing'])} extra={len(report['extra'])}")
    if report["missing"]:
        print(f"  missing: {', '.join(report['missing'][:20])}")
    if report["extra"]:
        print(f"  extra: {', '.join(report['extra'][:20])}")
    print(f"Words: min={report['word_min']} max={report['word_max']}")
    if report["input_errors"]:
        print(f"Input errors: {len(report['input_errors'])}")
        for message in report["input_errors"][:20]:
            print(f"  - {message}")
    print(f"Rows with soft warnings: {report['rows_with_warnings']}")
    print(f"Rows with hard failures: {report['rows_with_hard_failures']}")
    print(f"Hard failures: {len(report['hard_failures'])}")
    print(f"Soft warnings: {report['warning_count']}")
    if report["hard_failures"]:
        print("Hard-failure details:")
        for message in report["hard_failures"][:50]:
            print(f"  - {message}")
    if report["warning_count"]:
        print("Soft-warning examples:")
        shown = 0
        for row in report["rows"]:
            for warning in row["warnings"]:
                if shown >= 10:
                    break
                print(f"  - {row['registrationNumber']}: {warning}")
                shown += 1
            if shown >= 10:
                break
    print("RESULT:", "PASS (soft warnings only)" if not report["hard_failures"] else "FAIL")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip())
    parser.add_argument("summary", help="summaries JSONL file to audit")
    parser.add_argument("--start", type=int, default=0, help="first input record index (0-based)")
    parser.add_argument("--limit", type=int, default=None, help="number of records to check")
    parser.add_argument("--data", default="data/companies.jsonl", help="input JSONL path")
    parser.add_argument("--json", action="store_true", help="print the full JSON report")
    args = parser.parse_args()

    report = audit(args.summary, args.data, args.start, args.limit)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_report(report)
    return 0 if not report["hard_failures"] else 1


if __name__ == "__main__":
    raise SystemExit(main())