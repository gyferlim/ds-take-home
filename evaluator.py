"""Basic summary evaluation: completeness, length and a light numeric trace."""

from __future__ import annotations

import re
from typing import Any


MONEY_RE = re.compile(r"RM\s?(-?[\d,]+(?:\.\d+)?)\s*([kMm])?", re.IGNORECASE)
PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")


def _word_count(text: str) -> int:
    return len(re.findall(r"\S+", text))


def _close(a: float, b: float, tolerance: float = 0.01) -> bool:
    if b == 0:
        return abs(a) <= tolerance
    return abs(a - b) / abs(b) <= tolerance


def _section_body(text: str, heading: str) -> str:
    pattern = re.compile(rf"\*\*{re.escape(heading)}\*\*(.*?)(?=\n\*\*|\Z)", re.S | re.I)
    match = pattern.search(text)
    return match.group(1) if match else ""


def evaluate_summary(
    facts: dict[str, Any],
    summary: str,
    dry_run: bool = False,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    text = (summary or "").strip()
    if not text:
        return {"word_count": 0, "errors": ["empty summary"], "warnings": []}

    wc = _word_count(text)
    if wc < 80 or wc > 270:
        warnings.append(f"word count {wc} outside the 80-250 acceptable band")
    if wc < 120:
        warnings.append(f"word count {wc} is below the 120-word target")
    if not re.search(r"^\s*(?:[-*•]|\d+[.)])\s+", text, re.MULTILINE):
        warnings.append("summary is not in bullet-point form")
    if dry_run or "[dry-run" in text.lower():
        warnings.append("dry-run/template output, not an LLM summary")

    financial = _section_body(text, "Financial performance")
    if not re.search(r"Rating:\s*[ABCD]\s*\((?:Healthy|Okay|Marginal|Bad)\)", financial, re.I):
        warnings.append("Financial performance is missing a valid A-D rating line")

    litigation = _section_body(text, "Litigation")
    total_cases = int((facts.get("litigation") or {}).get("totalCases") or 0)
    if total_cases == 0:
        if not re.search(r"Rating:\s*None", litigation, re.I):
            warnings.append("Litigation should use Rating: None when there are zero matters")
        elif not re.search(r"^\s*[-*•]\s+", litigation, re.M):
            warnings.append("Litigation zero-matter section must still include a bullet/info line")
        elif not re.search(r"no litigation|no matters|none", litigation, re.I):
            warnings.append("Litigation zero-matter section should state that there are no matters")
    else:
        match = re.search(r"Rating:\s*Yes:\s*(\d+)", litigation, re.I)
        if not match:
            warnings.append("Litigation is missing a Yes: X rating line")
        elif int(match.group(1)) != total_cases:
            warnings.append(f"Litigation count {match.group(1)} does not match the facts total {total_cases}")
        elif not re.search(r"^\s*[-*•]\s+", litigation, re.M):
            warnings.append("Litigation section should include case bullets")

    concerns = _section_body(text, "Concerns and further investigation")
    if not re.search(r"Rating:\s*(?:require|insignificant)", concerns, re.I):
        warnings.append("Concerns section is missing a require/insignificant rating line")

    money_values = [float(v) for v in (facts.get("factMoneyValues") or [])]
    percent_values = [float(v) for v in (facts.get("factPercentValues") or [])]

    for match in MONEY_RE.finditer(text):
        raw = match.group(1).replace(",", "")
        try:
            value = float(raw)
        except ValueError:
            continue
        suffix = (match.group(2) or "").lower()
        if suffix == "k":
            value *= 1_000
        elif suffix == "m":
            value *= 1_000_000
        if not any(_close(value, fact) for fact in money_values):
            warnings.append(f"amount {match.group(0).strip()} not found in source facts")

    for match in PERCENT_RE.finditer(text):
        try:
            value = float(match.group(1))
        except ValueError:
            continue
        if not any(_close(value, fact, 0.005) for fact in percent_values):
            warnings.append(f"percentage {match.group(0).strip()} not found in source facts")

    return {"word_count": wc, "errors": errors, "warnings": warnings}
