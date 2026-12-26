"""Regression tests for output naming, summary validation and the audit."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from audit_summaries import _format_issues, audit  # noqa: E402
from output_naming import next_output_path, resolve_auto_output  # noqa: E402
from summarizer import LLMConfig, summarize, trim_summary  # noqa: E402
from validator import validate_summaries  # noqa: E402


def _summary(business: int = 3, financial: int = 3, litigation: int = 1, concerns: int = 2) -> str:
    def bullets(count: int) -> str:
        return "\n".join(f"- item {index}" for index in range(1, count + 1))

    return (
        "**Business and control**\n"
        f"{bullets(business)}\n\n"
        "**Financial performance**\n"
        "Rating: B (Okay)\n"
        f"{bullets(financial)}\n\n"
        "**Litigation**\n"
        "Rating: None\n"
        f"{bullets(litigation)}\n\n"
        "**Concerns and further investigation**\n"
        "Rating: insignificant\n"
        f"{bullets(concerns)}\n"
    )


def _bullet_count(text: str, heading: str) -> int:
    import re

    match = re.search(
        rf"\*\*{re.escape(heading)}\*\*(.*?)(?=\n\*\*|\Z)",
        text,
        re.S | re.I,
    )
    body = match.group(1) if match else ""
    return len(re.findall(r"^\s*[-*•]\s+", body, re.M))


def _overlong_summary() -> str:
    summary = _summary(business=4, financial=4, litigation=3, concerns=4)
    long_bullet = "- " + " ".join(f"detail{index}" for index in range(200))
    marker = "**Concerns and further investigation**\nRating: insignificant\n- item 1"
    return summary.replace(marker, f"**Concerns and further investigation**\nRating: insignificant\n{long_bullet}\n- item 1")


class OutputNamingTests(unittest.TestCase):
    def test_next_output_path_increments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            first = next_output_path(directory)
            self.assertEqual(first.name, f"{datetime.now():%y%m%d}1.jsonl")
            first.write_text("")
            second = next_output_path(directory)
            self.assertEqual(second.name, f"{datetime.now():%y%m%d}2.jsonl")

    def test_resolve_auto_output_reuses_latest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / f"{datetime.now():%y%m%d}1.jsonl").write_text("")
            (directory / f"{datetime.now():%y%m%d}2.jsonl").write_text("")
            self.assertEqual(resolve_auto_output(directory).name, f"{datetime.now():%y%m%d}2.jsonl")


class SummaryValidationTests(unittest.TestCase):
    def test_duplicate_and_empty_rows_are_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "summaries.jsonl"
            rows = [
                {"registrationNumber": "SYN-000001", "summary": _summary()},
                {"registrationNumber": "SYN-000002", "summary": _summary()},
                {"registrationNumber": "SYN-000001", "summary": _summary()},
                {"registrationNumber": "SYN-000003", "summary": "   "},
            ]
            path.write_text("".join(f"{__import__('json').dumps(row)}\n" for row in rows), encoding="utf-8")
            summaries, errors, _ = validate_summaries(
                path,
                expected_ids=["SYN-000001", "SYN-000002", "SYN-000003"],
            )
            self.assertEqual(len(summaries), 2)
            self.assertTrue(any("duplicate" in error for error in errors))
            self.assertTrue(any("empty summary" in error for error in errors))
            self.assertTrue(any("missing" in error for error in errors))


class AuditTests(unittest.TestCase):
    def test_format_issues_catch_bad_bullets_and_word_cap(self) -> None:
        summary = _summary(financial=5) + " " + ("word " * 300)
        issues = _format_issues("SYN-000001", summary)
        self.assertTrue(any("Financial performance has 5 bullets" in issue for issue in issues))
        self.assertTrue(any("exceeds the 250-word hard cap" in issue for issue in issues))

    def test_final_50_passes_with_no_hard_failures(self) -> None:
        report = audit(ROOT / "summaries" / "2612262.jsonl", start=0, limit=50)
        self.assertEqual(report["found"], 50)
        self.assertEqual(report["missing"], [])
        self.assertEqual(report["extra"], [])
        self.assertEqual(report["hard_failures"], [])


class OverlongSummaryTests(unittest.TestCase):
    def test_trim_summary_removes_optional_bullets(self) -> None:
        summary = _overlong_summary()
        self.assertGreater(len(summary.split()), 250)

        trimmed = trim_summary(summary)

        self.assertLessEqual(len(trimmed.split()), 250)
        self.assertIn("Rating: B (Okay)", trimmed)
        self.assertIn("Rating: None", trimmed)
        self.assertIn("Rating: insignificant", trimmed)
        self.assertGreaterEqual(_bullet_count(trimmed, "Business and control"), 2)
        self.assertGreaterEqual(_bullet_count(trimmed, "Financial performance"), 2)
        self.assertGreaterEqual(_bullet_count(trimmed, "Litigation"), 1)
        self.assertGreaterEqual(_bullet_count(trimmed, "Concerns and further investigation"), 1)

    def test_overlong_draft_is_trimmed_without_second_llm_call(self) -> None:
        calls: list[str | None] = []

        def fake_llm(facts: dict, config: LLMConfig, correction: str | None = None) -> tuple[str, dict]:
            calls.append(correction)
            if correction is None:
                return _overlong_summary(), {"choices": []}
            return _summary(), {"choices": []}

        with mock.patch("summarizer.call_llm", side_effect=fake_llm):
            summary, _ = summarize(
                {},
                LLMConfig(api_key="test", base_url="http://localhost:1/v1", model="test"),
            )

        self.assertEqual(len(calls), 1)
        self.assertIsNone(calls[0])
        self.assertLessEqual(len(summary.split()), 250)

    def test_trim_summary_falls_back_to_word_trimming(self) -> None:
        summary = _summary(business=2, financial=2, litigation=1, concerns=1)
        long_bullet = "- " + " ".join(f"detail{index}" for index in range(120))
        summary = summary.replace("- item 1", long_bullet)
        self.assertGreater(len(summary.split()), 250)

        trimmed = trim_summary(summary)

        self.assertLessEqual(len(trimmed.split()), 250)
        self.assertGreaterEqual(_bullet_count(trimmed, "Business and control"), 2)
        self.assertGreaterEqual(_bullet_count(trimmed, "Financial performance"), 2)
        self.assertGreaterEqual(_bullet_count(trimmed, "Litigation"), 1)
        self.assertGreaterEqual(_bullet_count(trimmed, "Concerns and further investigation"), 1)


if __name__ == "__main__":
    unittest.main()