"""Validation for company records and summary files."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REG_RE = re.compile(r"^SYN-\d{6}$")
REQUIRED_TOP_LEVEL = ("registrationNumber", "profile", "relationships", "financials", "litigation")
REQUIRED_PROFILE = (
    "companyName",
    "status",
    "companyType",
    "incorporationDate",
    "industry",
    "state",
    "natureOfBusiness",
    "shareCapital",
    "formerNames",
)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_company(record: Any, index: int | None = None) -> list[str]:
    """Return a list of human-readable validation errors (empty means valid)."""
    where = f"record {index}" if index is not None else "record"
    if not isinstance(record, dict):
        return [f"{where}: not a JSON object"]

    errors: list[str] = []
    for key in REQUIRED_TOP_LEVEL:
        if key not in record:
            errors.append(f"{where}: missing top-level key {key!r}")

    reg = record.get("registrationNumber")
    if not isinstance(reg, str) or not REG_RE.match(reg):
        errors.append(f"{where}: registrationNumber must match SYN-######")

    profile = record.get("profile")
    if not isinstance(profile, dict):
        errors.append(f"{where}: profile must be an object")
    else:
        for key in REQUIRED_PROFILE:
            if key not in profile:
                errors.append(f"{where}: profile.{key} missing")
        if not isinstance(profile.get("shareCapital"), int) or isinstance(profile.get("shareCapital"), bool):
            errors.append(f"{where}: profile.shareCapital must be an integer")
        if not isinstance(profile.get("formerNames"), list):
            errors.append(f"{where}: profile.formerNames must be an array")

    relationships = record.get("relationships")
    if not isinstance(relationships, dict):
        errors.append(f"{where}: relationships must be an object")
    else:
        for key in ("directors", "shareholders"):
            if not isinstance(relationships.get(key), list):
                errors.append(f"{where}: relationships.{key} must be an array")

    financials = record.get("financials")
    if not isinstance(financials, dict) or not isinstance(financials.get("years"), list):
        errors.append(f"{where}: financials.years must be an array")

    litigation = record.get("litigation")
    if not isinstance(litigation, dict) or not isinstance(litigation.get("cases"), list):
        errors.append(f"{where}: litigation.cases must be an array")

    return errors


def validate_summaries(
    path: str | Path,
    expected_ids: set[str] | list[str] | None = None,
) -> tuple[dict[str, str], list[str], list[str]]:
    """Read a summaries JSONL file.

    Returns (summaries, errors, warnings). Duplicate IDs are an error; the
    last value is returned for inspection but the file is not considered valid.
    """
    p = Path(path)
    summaries: dict[str, str] = {}
    errors: list[str] = []
    warnings: list[str] = []

    if not p.is_file():
        return {}, [f"{p}: file not found"], warnings

    seen: set[str] = set()
    with p.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"{p}:{lineno}: invalid JSON: {exc}")
                continue
            if not isinstance(obj, dict):
                errors.append(f"{p}:{lineno}: expected an object")
                continue
            reg = obj.get("registrationNumber")
            summary = obj.get("summary")
            if not isinstance(reg, str) or not REG_RE.match(reg):
                errors.append(f"{p}:{lineno}: invalid or missing registrationNumber")
                continue
            if not isinstance(summary, str) or not summary.strip():
                errors.append(f"{p}:{lineno}: empty summary for {reg}")
                continue
            if reg in seen:
                errors.append(f"{p}:{lineno}: duplicate registrationNumber {reg}")
                continue
            seen.add(reg)
            summaries[reg] = summary

    if expected_ids is not None:
        expected = set(expected_ids)
        missing = sorted(expected - set(summaries))
        extras = sorted(set(summaries) - expected)
        if missing:
            errors.append(f"missing {len(missing)} registration number(s): {', '.join(missing[:10])}")
        if extras:
            errors.append(f"unexpected {len(extras)} registration number(s): {', '.join(extras[:10])}")

    return summaries, errors, warnings
