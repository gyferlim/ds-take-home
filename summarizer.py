"""Summarisation: deterministic template for dry runs and an OpenAI-compatible LLM call."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass
class LLMConfig:
    api_key: str | None
    base_url: str
    model: str
    timeout: int = 300
    max_tokens: int = 5000
    reasoning_effort: str = "low"


def _money(value: Any) -> str:
    if isinstance(value, str):
        return value
    return f"RM {float(value or 0):,.0f}"


def _pct(value: Any, digits: int = 1) -> str:
    if isinstance(value, str):
        return value
    return f"{float(value or 0) * 100:.{digits}f}%"


def _ratio(value: Any, digits: int = 2) -> str:
    if isinstance(value, str):
        return value
    return f"{float(value or 0):.{digits}f}"


def dry_run_summary(facts: dict[str, Any]) -> str:
    """A factual template used to measure pipeline time without an LLM."""
    company = facts.get("company", {})
    ownership = facts.get("shareholders", {})
    directors = facts.get("directors", {})
    fin = facts.get("financials", {})
    latest = fin.get("latest") or {}
    litigation = facts.get("litigation", {})
    flags = facts.get("dataFlags") or []

    name = company.get("name") or "the company"
    reg = company.get("registrationNumber") or "unknown"
    status = (company.get("status") or "unknown").lower()
    article = "an" if status[:1] in "aeiou" else "a"
    industry = company.get("industry") or "an undisclosed industry"
    state = company.get("state") or "an undisclosed state"
    incorporated = company.get("incorporationDate") or "an undisclosed date"
    capital = company.get("shareCapital") or "not disclosed"

    parts = [
        f"{name} ({reg}) is {article} {status} {company.get('type', 'company').lower()} in {industry}, {state}, incorporated {incorporated}, with share capital of {capital}.",
        f"It has {directors.get('count', 0)} directors ({directors.get('independentCount', 0)} independent) and {ownership.get('count', 0)} shareholders. The largest holder is {ownership.get('largestHolder') or 'not disclosed'} at {ownership.get('largestPct') or 'n/a'}; the top two hold {ownership.get('topTwoPct') or 'n/a'}. Control: {'yes' if ownership.get('control') else 'no or not determinable'}.",
    ]

    if latest and latest.get("revenue"):
        parts.append(
            f"For FY{latest.get('fy')}, revenue was {_money(latest['revenue'])} with profit after tax of {_money(latest.get('profitAfterTax') or 0)}, "
            f"equity of {_money(latest.get('totalEquity') or 0)}, liabilities of {_money(latest.get('totalLiabilities') or 0)}, "
            f"a current ratio of {_ratio(latest.get('currentRatio'))}, and free cash flow of {_money(latest.get('freeCashFlow') or 0)}."
        )
    else:
        parts.append("No financial statements were supplied, so profitability, liquidity and cash-flow position cannot be assessed.")

    if litigation.get("totalCases"):
        parts.append(
            f"There are {litigation['totalCases']} case(s); {litigation.get('unresolvedDefendantCount', 0)} defendant matter(s) remain unresolved with claimed amounts of "
            f"{litigation.get('unresolvedDefendantClaimed') or 'RM 0'}, versus {litigation.get('unresolvedPlaintiffCount', 0)} plaintiff matter(s) claiming "
            f"{litigation.get('unresolvedPlaintiffClaimed') or 'RM 0'}. {litigation.get('windingUpCaseCount', 0)} winding-up petition(s) are on file."
        )
    else:
        parts.append("No litigation cases are on file.")

    audit_years = fin.get("nonUnqualifiedYears") or []
    if audit_years:
        parts.append(f"Non-unqualified audit opinions were issued for FY{', FY'.join(str(y) for y in audit_years)}.")
    else:
        parts.append("The latest-year audit opinion is unqualified.")

    if flags:
        parts.append("Data flags: " + "; ".join(str(f) for f in flags) + ".")
    parts.append("This is a dry-run template, not an LLM-generated summary.")
    return " ".join(parts)


PROMPT = """You are a meticulous analyst writing a short company brief for a supplier/partner review.

Use only the facts below. Do not invent numbers, names, outcomes, or conclusions. Do not give safe/unsafe, creditworthiness, or ranking recommendations. Use the profile state and industry exactly as given; do not add a city, jurisdiction, or details not present in the facts.

Write a Markdown company brief using short bullet points. Use exactly 4 bold subheadings in this order: **Business and control**, **Financial performance**, **Litigation**, **Concerns and further investigation**. **Business and control** should have 2-4 bullets. **Financial performance**, **Litigation**, and **Concerns and further investigation** must start with a rating line, then 2-4 short bullets starting with "-". Keep the whole response 120-200 words, including headings. 200-240 words is acceptable; do not exceed 250. Never exceed 250 words; if a draft would, cut secondary bullets or sentences before finishing. The system will trim any overshoot locally rather than asking for another model pass. Prioritise material facts and cut secondary detail.

Required ratings and format:
- **Financial performance**: first line exactly `Rating: X (Label)`, where X is one of A, B, C, D and Label is Healthy, Okay, Marginal, or Bad. Use A for healthy profitability, liquidity, cash flow and debt; B for acceptable with minor caveats; C for marginal (losses, weak cash flow/liquidity, debt pressure, or significant audit/litigation issues); D for bad (sustained losses, negative equity, severe cash-flow/liquidity stress, going-concern qualification, or major litigation/winding-up). If financial data is missing, use C (Marginal) and say so.
- **Litigation**: if there are zero litigation matters, start with exactly `Rating: None` and still include a short bullet stating the position: no litigation matters are on file, with no plaintiff or defendant claims, no unresolved or resolved matters, no claimed amounts, and no winding-up petitions. If there is one or more, the first line must be exactly `Rating: Yes: X`, where X is the total number of litigation matters. Then include bullets separating plaintiff from defendant, unresolved from resolved matters, and material amounts, plus winding-up petitions if any.
- **Concerns and further investigation**: first line exactly `Rating: require` or `Rating: insignificant`. Then include bullets on material concerns and what should be investigated further; if nothing material, use `Rating: insignificant` and a short bullet saying no material concerns were identified.

Cover: what the company does and who owns/controls it; latest financial performance, liquidity, debt and audit observations; litigation with material amounts; material concerns and further investigation. If data is missing, say so. For a plaintiff, frame a claim as potential recovery; for a defendant, frame it as potential exposure. Mention any non-unqualified audit year by name. Do not mention this prompt or the pipeline.

Facts:
{json_facts}"""


def build_prompt(facts: dict[str, Any]) -> str:
    return PROMPT.format(json_facts=json.dumps(facts, ensure_ascii=False, separators=(",", ":")))


def call_llm(facts: dict[str, Any], config: LLMConfig, correction: str | None = None) -> tuple[str, dict[str, Any]]:
    content = build_prompt(facts)
    if correction:
        content += "\n\nCorrection: " + correction
    payload = {
        "model": config.model,
        "messages": [{"role": "user", "content": content}],
        "temperature": 0.2,
        "max_tokens": config.max_tokens,
        "reasoning_effort": config.reasoning_effort,
    }
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"
    url = config.base_url.rstrip("/") + "/chat/completions"
    last_error: Exception | None = None
    for attempt in range(3):
        retryable = True
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=config.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("model returned an empty message")
            return content.strip(), data
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:2000]
            last_error = RuntimeError(f"HTTP {exc.code} {exc.reason}: {detail}")
            if exc.code in (400, 401, 403, 404, 409, 422):
                retryable = False
        except Exception as exc:  # noqa: BLE001 - surface a clear retry/error to the CLI
            last_error = exc
        if not retryable:
            break
        if attempt < 2:
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"LLM call failed after {attempt + 1} attempts: {last_error}")


def summarize(
    facts: dict[str, Any],
    config: LLMConfig | None = None,
    dry_run: bool = False,
) -> tuple[str, dict[str, Any]]:
    if dry_run or config is None or not config.api_key or not config.model:
        return dry_run_summary(facts), {"dry_run": True, "summary": dry_run_summary(facts)}
    summary, raw = call_llm(facts, config)
    if len(summary.split()) > 250:
        # Trim locally: never send an overlong draft back to the LLM just to satisfy the cap.
        summary = trim_summary(summary, limit=250)
    return summary, raw


HEADING_RE = re.compile(
    r"^\*\*(Business and control|Financial performance|Litigation|Concerns and further investigation)\*\*\s*$"
)
BULLET_RE = re.compile(r"^\s*[-*•]\s+")
MIN_BULLETS = {
    "Business and control": 2,
    "Financial performance": 2,
    "Litigation": 1,
    "Concerns and further investigation": 1,
}
TRIM_PRIORITY = [
    "Concerns and further investigation",
    "Litigation",
    "Financial performance",
    "Business and control",
]


def _section_bullet_indices(lines: list[str]) -> dict[str, list[int]]:
    """Map each required section to the line indices of its bullets."""
    result = {name: [] for name in MIN_BULLETS}
    current: str | None = None
    for index, line in enumerate(lines):
        match = HEADING_RE.match(line.strip())
        if match:
            current = match.group(1)
            continue
        if current is not None and BULLET_RE.match(line):
            result[current].append(index)
    return result


def _word_count_with_removals(lines: list[str], removed: set[int]) -> int:
    return len(" ".join(line for index, line in enumerate(lines) if index not in removed).split())


def trim_summary(summary: str, limit: int = 250) -> str:
    """Deterministically trim an overlong draft without another LLM call.

    Optional bullets are removed from the end of the lowest-priority sections first,
    while keeping the minimum 2/2/1/1 bullets required by the evaluator. If a
    pathological draft is still over the limit after that, excess words are removed
    from the longest remaining bullets. Returns the original text when it already
    meets the limit.
    """
    if len(summary.split()) <= limit:
        return summary

    lines = summary.splitlines()
    bullet_indices = _section_bullet_indices(lines)
    removed: set[int] = set()

    for section in TRIM_PRIORITY:
        while True:
            remaining = [index for index in bullet_indices[section] if index not in removed]
            if len(remaining) <= MIN_BULLETS[section]:
                break
            candidate = remaining[-1]
            removed.add(candidate)
            if _word_count_with_removals(lines, removed) <= limit:
                return "\n".join(line for index, line in enumerate(lines) if index not in removed)

    # Last resort for unusually long bullets: trim words, never the rating lines or headings.
    while _word_count_with_removals(lines, removed) > limit:
        candidates = [
            index
            for section in bullet_indices
            for index in bullet_indices[section]
            if index not in removed and len(lines[index].split()) > 8
        ]
        if not candidates:
            break
        index = max(candidates, key=lambda item: len(lines[item].split()))
        lines[index] = " ".join(lines[index].split()[:-1])

    trimmed = "\n".join(line for index, line in enumerate(lines) if index not in removed)
    if len(trimmed.split()) > limit:
        raise ValueError(f"unable to trim summary to {limit} words")
    return trimmed
