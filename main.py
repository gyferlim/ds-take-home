"""Orchestrate loading, analysis, summarisation and evaluation."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from company_analysis import analyze_company
from evaluator import evaluate_summary
from financial_analysis import analyze_financials
from loader import load_jsonl
from output_naming import next_output_path
from summarizer import LLMConfig, summarize
from validator import validate_company, validate_summaries


def load_env(path: str | Path | None = None) -> None:
    """Load KEY=VALUE pairs from .env without overriding real environment variables."""
    p = Path(path or (Path(__file__).resolve().parent / ".env"))
    if not p.is_file():
        return
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export "):].strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(key, value)


def _is_local_base(base_url: str) -> bool:
    return base_url.startswith(("http://localhost", "http://127.0.0.1", "http://[::1]"))


def _make_llm_config(
    base_url: str,
    model: str,
    api_key_env: str,
    max_tokens: int,
    reasoning_effort: str,
) -> LLMConfig:
    return LLMConfig(
        api_key=os.getenv(api_key_env, ""),
        base_url=base_url,
        model=model,
        max_tokens=max_tokens,
        reasoning_effort=reasoning_effort,
    )


def _llm_config_usable(config: LLMConfig) -> bool:
    return bool(config.base_url and config.model and (config.api_key or _is_local_base(config.base_url)))


def _write_outputs(rows: list[dict], raw_items: list[dict], out_path: Path, raw_dir: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    raw_dir.mkdir(parents=True, exist_ok=True)
    for item in raw_items:
        (raw_dir / f"{item['registrationNumber']}.json").write_text(
            json.dumps(item, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarise company records.")
    parser.add_argument("--input", default="data/companies.jsonl")
    parser.add_argument("--limit", type=int, default=None, help="Process up to N records")
    parser.add_argument("--start", type=int, default=0, help="Start at this record index (0-based)")
    parser.add_argument("--resume", action="store_true", help="Skip registration numbers already present in --out")
    parser.add_argument("--out", default="summaries/pilot10.jsonl")
    parser.add_argument("--auto-out", action="store_true", help="Choose summaries/YYMMDD<N>.jsonl automatically")
    parser.add_argument("--dry-run", action="store_true", help="Use the deterministic template, no LLM call")
    parser.add_argument("--raw-dir", default="runs/raw")
    parser.add_argument("--model", default=os.getenv("LLM_MODEL", ""))
    parser.add_argument("--base-url", default=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"))
    parser.add_argument("--api-key-env", default="LLM_API_KEY")
    parser.add_argument("--max-tokens", type=int, default=int(os.getenv("LLM_MAX_TOKENS", "5000")))
    parser.add_argument(
        "--reasoning-effort",
        default=os.getenv("LLM_REASONING_EFFORT", "low"),
        choices=("low", "medium", "high", "none"),
    )
    parser.add_argument("--fallback-base-url", default=os.getenv("LLM_FALLBACK_BASE_URL", ""))
    parser.add_argument("--fallback-model", default=os.getenv("LLM_FALLBACK_MODEL", ""))
    parser.add_argument("--fallback-api-key-env", default="LLM_FALLBACK_API_KEY")
    parser.add_argument("--no-fallback", action="store_true", help="Disable automatic fallback to LLM_FALLBACK_*")
    return parser.parse_args()


def main() -> int:
    load_env()
    args = _parse_args()
    if args.auto_out:
        args.out = str(next_output_path("summaries"))
        print(f"Auto output: {args.out}", flush=True)
    t0 = time.perf_counter()
    records = load_jsonl(args.input)
    selected = (
        records[args.start : args.start + args.limit]
        if args.limit is not None
        else records[args.start:]
    )
    out_path = Path(args.out)
    existing_rows: list[dict] = []
    expected_ids = [r["registrationNumber"] for r in selected]
    if args.resume and out_path.is_file():
        existing, _, _ = validate_summaries(out_path)
        completed = set(existing)
        existing_rows = [
            {"registrationNumber": reg, "summary": summary}
            for reg, summary in existing.items()
        ]
        selected = [r for r in selected if r["registrationNumber"] not in completed]
        print(f"Resume: {len(completed)} already complete; {len(selected)} remaining")
        if not selected:
            print("Nothing to do; all selected summaries exist.")
            return 0

    validation_errors: list[str] = []
    for index, record in enumerate(selected, 1):
        errors = validate_company(record, index)
        if errors:
            validation_errors.extend(errors)
    if validation_errors:
        print("Company validation failed:")
        for error in validation_errors:
            print(f"  - {error}")
        return 1

    timings: dict[str, float] = {}
    t = time.perf_counter()
    analyses: list[tuple[dict, dict]] = []
    for record in selected:
        fin = analyze_financials(record)
        facts = analyze_company(record, fin)
        analyses.append((record, facts))
    timings["analysis"] = time.perf_counter() - t

    primary_config = _make_llm_config(
        args.base_url,
        args.model,
        args.api_key_env,
        args.max_tokens,
        args.reasoning_effort,
    )
    fallback_config = None
    if not args.no_fallback:
        fallback_config = _make_llm_config(
            args.fallback_base_url,
            args.fallback_model,
            args.fallback_api_key_env,
            args.max_tokens,
            args.reasoning_effort,
        )

    configs = [c for c in (primary_config, fallback_config) if _llm_config_usable(c)]
    if not args.dry_run and not configs:
        print(
            "LLM mode needs a usable backend. Set LLM_BASE_URL/LLM_MODEL/LLM_API_KEY, "
            "or LLM_FALLBACK_BASE_URL/LLM_FALLBACK_MODEL/LLM_FALLBACK_API_KEY. "
            "Localhost/127.0.0.1 endpoints may use a blank key. Or rerun with --dry-run.",
            file=sys.stderr,
        )
        return 2
    if not args.dry_run and not _llm_config_usable(primary_config) and configs:
        print("Primary LLM is not configured/usable; using fallback backend.")
    active_config = configs[0]
    fallback_config = configs[1] if len(configs) > 1 else None

    rows: list[dict] = list(existing_rows)
    raw_items: list[dict] = []
    raw_dir = Path(args.raw_dir) / out_path.stem
    t = time.perf_counter()
    for record, facts in analyses:
        reg = record["registrationNumber"]
        company_t0 = time.perf_counter()
        try:
            summary, raw = summarize(facts, active_config, dry_run=args.dry_run)
            backend_name = "dry-run" if args.dry_run else "primary"
        except Exception as exc:
            if fallback_config is None:
                print(f"  {reg}: LLM failed: {exc}", file=sys.stderr)
                return 1
            print(f"  {reg}: primary LLM failed ({exc}); trying fallback...", flush=True)
            try:
                summary, raw = summarize(facts, fallback_config, dry_run=args.dry_run)
            except Exception as fallback_exc:
                print(f"  {reg}: fallback LLM also failed: {fallback_exc}", file=sys.stderr)
                return 1
            backend_name = "fallback"
            active_config = fallback_config
            fallback_config = None
            print("  Switched to fallback for the rest of this run.", flush=True)

        evaluation = evaluate_summary(facts, summary, dry_run=args.dry_run)
        elapsed = time.perf_counter() - company_t0
        rows.append({"registrationNumber": reg, "summary": summary})
        raw_items.append(
            {
                "registrationNumber": reg,
                "evaluation": evaluation,
                "response": raw,
                "backend": backend_name,
                "dry_run": args.dry_run,
            }
        )
        print(
            f"  {reg}: {evaluation['word_count']} words, "
            f"{len(evaluation['errors'])} errors, {len(evaluation['warnings'])} warnings, "
            f"{elapsed:.2f}s",
            flush=True,
        )
        _write_outputs(rows, raw_items, out_path, raw_dir)
    timings["generation"] = time.perf_counter() - t

    t = time.perf_counter()
    _write_outputs(rows, raw_items, out_path, raw_dir)
    timings["write"] = time.perf_counter() - t

    summaries, errors, warnings = validate_summaries(
        out_path,
        expected_ids=expected_ids,
    )
    timings["validate"] = time.perf_counter() - t

    print(f"Loaded {len(records)} records; selected {len(selected)}")
    print(f"Analysis: {timings['analysis']:.3f}s")
    print(f"Generation: {timings['generation']:.3f}s")
    print(f"Write: {timings['write']:.3f}s")
    print(f"Validate: {timings['validate']:.3f}s")
    print(f"Total: {time.perf_counter() - t0:.3f}s")
    print(f"Output: {out_path} ({len(summaries)} summaries)")
    if errors:
        print("Output validation errors:")
        for error in errors:
            print(f"  - {error}")
    if warnings:
        print("Output validation warnings:")
        for warning in warnings:
            print(f"  - {warning}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
