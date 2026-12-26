# Case Study — Company Summaries

**Assessment version:** 2026.11 (`ds-v2026.11`)  
**Repo:** `gyferlim/ds-take-home`  
**Status:** `summaries/2612262.jsonl` is the complete 50-company final: 50/50 unique summaries, 176–250 words, no row over 250, all rating lines, and no hard audit failures. It carries 66 soft “amount/percentage not found in source facts” warnings across 29 rows; these are mostly derived figures missing from the evaluator’s narrow fact list. `2612261.jsonl` is the 20-company sample (indices 10–29). A second full pass into `2612263.jsonl` reached 7/50 before the primary LLM endpoint refused connections; the watcher is retrying and will resume automatically. This note is updated as work proceeds, with an append-only work log at the end.

## What a good summary is for this team, and why

The team vets companies before choosing them as suppliers or project partners. Each record is long: profile, directors and shareholders, up to three years of financial statements and ratios, and court cases. A reviewer needs to decide quickly whether a company deserves a closer look, not read every field.

A good summary for this team should therefore be:

- **Decision-oriented.** It should surface the things that change the risk view: profitability, liquidity, cash flow, debt, going-concern/audit issues, litigation exposure, ownership concentration, and missing data.
- **Concise but complete enough to act on.** Target 120–200 words, with 200–240 acceptable and a 250-word hard cap. It should use short sections and bullets so a reviewer can scan it, while still giving the material numbers and counts needed for follow-up.
- **Conclusive where the data supports a verdict.** Financial performance gets an A–D rating (Healthy, Okay, Marginal, Bad). Litigation gets `None` when there are zero matters, or `Yes: X` with the total matter count, then the relevant plaintiff/defendant, resolved/unresolved, and amount detail. Concerns get `require` or `insignificant`, then the specific follow-up items.
- **Accurate and honest about gaps.** It must not invent numbers, outcomes, or conclusions. If financial data, audit opinions, or litigation records are missing, it should say so. Derived figures should be traceable to the record.
- **Structured for comparison.** Consistent sections and rating lines make it easier to compare companies and to score the system itself.

Why this matters: the team’s bottleneck is attention, not data storage. A summary that consistently puts the material facts and risks first lets a reviewer triage faster and focus deep diligence on the companies that need it. Ratings and counts make the summary more useful than a prose paragraph because they give an immediate signal and a clear audit trail.

## What you built

The system is a Python pipeline around the supplied `data/companies.jsonl`:

- **Deterministic analysis (`loader.py`, `financial_analysis.py`, `company_analysis.py`).** It parses the 50 records, computes financial metrics, extracts governance/shareholding facts, and builds a structured fact set including litigation totals, roles, statuses, and claimed amounts. This keeps the numbers and counts out of the LLM’s hands where possible.
- **LLM summarisation (`summarizer.py`).** An OpenAI-compatible chat-completions call turns the fact set into a Markdown brief with four sections: **Business and control**, **Financial performance**, **Litigation**, and **Concerns and further investigation**. The prompt requires the rating lines, bullet points, a 120–200-word target (200–240 acceptable, 250 hard cap), and a correction retry when a response exceeds the cap. The current local model is `unsloth/Muse-Glimmer-1.5-30B-GGUF` through an OpenAI-compatible endpoint; the same interface supports other providers.
- **Evaluation and validation (`evaluator.py`, `validator.py`, `validate_summaries.py`).** The evaluator checks word count, bullet/rating format, litigation counts against the facts, and whether money/percentage figures appear in the source facts. The validator checks the output file for valid JSON, unique/non-empty registration numbers, and no unexpected IDs.
- **Audit and tests (`scripts/audit_summaries.py`, `tests/`).** The audit re-evaluates every row against deterministic facts, enforces coverage/rating/word/bullet format, and separates soft fact-lookup warnings from hard failures. Five unit/integration tests cover output naming, duplicate/empty rows, bad formats, and the final 50/50 audit.
- **Orchestration and resilience (`main.py`, `watch_resume.py`, `output_naming.py`).** `main.py` processes a selected range, writes output and raw responses incrementally after each company, supports resume, and can fall back to a secondary LLM endpoint if the primary fails. `watch_resume.py` checks the backend every 5 minutes, tries primary then fallback, selects a loaded text model, and resumes the missing companies. `output_naming.py` implements date-based versions (`YYMMDD1.jsonl`, `YYMMDD2.jsonl`, …) and counts records in the input file.
- **Configuration and examples (`.env.example`, `llm_backends.example.md`).** These document OpenAI-compatible, Claude-via-gateway, Ollama, and llama.cpp setups, plus primary/fallback credentials without committing secrets.
- **Viewer.** The supplied FastAPI/HTML viewer reads `summaries/*.jsonl` and renders Markdown, with side-by-side version comparison. It is running locally at `http://127.0.0.1:8000`.

**Status.** The current deliverable is `summaries/2612262.jsonl`, a 50-company complete run covering dataset indices 0–49. It uses the rated format, has no duplicates/extras, 176–250 words, no row over 250, and passes the audit with zero hard failures. `2612261.jsonl` is the 20-company sample (indices 10–29) kept as an earlier reference. A second full pass into `2612263.jsonl` reached 7/50 before the primary LLM endpoint refused connections; the watcher is retrying and will resume. A 10-company pilot (`runs/pilot10_bullets.jsonl`) and a 12-company pre-resume partial (`runs/rated20.jsonl`) were development artifacts and have been moved out of `summaries/` so the final output folder is clean.

## How you know whether it’s good

I use several layers of evidence, from schema to behaviour:

- **Schema and coverage.** The validator enforces valid JSON, unique/non-empty registration numbers, and no unexpected IDs. `2612262.jsonl` is 50/50 unique with no missing/extra IDs; `2612261.jsonl` is 20/20. The full input has 50 records, so the watcher’s default total is 50, and a resume check reports “50 already complete; 0 remaining.”
- **Format and content checks.** The evaluator and `audit_summaries.py` flag missing/invalid rating lines, a `Yes: X` litigation count that disagrees with the facts, word counts outside the 80–250 band, bullet-count deviations, and money/percentage values not found in the source facts. Final validation: 50/50 unique summaries, no duplicates/extras, all with rating lines, 176–250 words, no row over 250, and zero hard failures. The final raw pass records 66 warnings across 29 rows; all are “amount/percentage not found in source facts,” mostly derived/aggregated figures that the evaluator’s narrower `factMoneyValues` list does not include. 21 rows are warning-free. The 20-company sample records 31 warnings across 13 rows, with 7 warning-free.
- **Operational tests.** The watcher was tested offline (exit 3), with a complete output (exit 0, no rerun), with a partial output plus mock backend (3/10 → 10/10), and with a late backend start (offline, then online, then 10/10). The fallback was tested with a refused primary and a working fallback mock: 1/1 completed at 246 words with 0 warnings, and the raw record recorded `backend: fallback`. Auto-output naming was tested by creating `2612261.jsonl` and `2612262.jsonl`; the watcher reported `0/50` when no limit was set and reused a date file for a 1/1 resume test. The full 50 first pass completed, resume is idempotent (50/50, 0 remaining), the watcher exits 0 on the complete file, and five unit/integration tests pass. The second full pass reached 7/50 before the primary endpoint refused connections; the watcher is retrying.
- **Timing.** The first full 50 took about 80 minutes end to end; the 30 remaining companies took 2,526 seconds (42 minutes) at 45–200 seconds each. The second pass reached 7/50 in about 15 minutes before the endpoint outage. The full 50 is therefore practical on this backend, though batching or a higher-quota endpoint would reduce wall-clock time.

Known limitations: there is no human-labelled benchmark yet, so “good” is currently defined by the rubric and automated checks rather than measured against expert judgements. The complete 50-company file is 176–250 words with no hard failures, but it records 66 amount/percentage warnings across 29 rows; these are mostly derived figures missing from the evaluator’s narrow fact list, and some may need fact-extraction review. The 20-company sample is 203–250 words with 31 warnings across 13 rows. The model can also produce minor factual/formatting noise. A second full pass (`2612263.jsonl`) was paused at 7/50 by an LLM endpoint outage; the first full pass (`2612262.jsonl`) remains the complete final.

## What you’d do next, and how you’d keep improving it

1. **Treat `2612262.jsonl` as the stable final.** It is 50/50, 176–250 words, all rating lines, and zero hard audit failures; its 66 warnings are amount/percentage “not in facts” checks and mostly false positives. Keep `2612261.jsonl` as the 20-company reference and `2612263.jsonl` as the second-pass comparison if it completes.
2. **Keep date-based versions and resume.** Use `main.py --auto-out` or `watch_resume.py --auto-out` so each run creates/reuses `YYMMDD<N>.jsonl`; compare `2612262` and `2612263` in the viewer. The watcher is idempotent and will resume the second pass automatically when the backend returns.
3. **Build a small evaluation set.** Have a reviewer label 20–30 summaries for accuracy, completeness, rating appropriateness, and actionability. Use those labels to calibrate the A–D and require/insignificant criteria, and to measure the system rather than only its own checks.
4. **Improve the evaluator.** Include all source money/percentage values (including derived/aggregated amounts) or add a separate fact-extraction audit; distinguish “not in facts” from “derived correctly.” Add tests for rating lines, litigation counts, zero-litigation info bullets, bullet-count limits, and word-cap corrections.
5. **Tighten operations.** Track latency, token use, failure rates, and fallback usage per company; add retries/backoff and a clear primary/fallback report. Consider structured metadata alongside the Markdown so ratings and counts can be validated without parsing prose.
6. **Keep the case study current.** Update this file after each version run, test, or model/config change: what changed, what the evidence shows, and what remains. The final submission should state clearly whether the 50-company run is complete or a sample, and why.

The complete 50/50 deliverable and validation report are in `2612262.jsonl`; the second-pass QA is paused only by the LLM endpoint outage and will resume automatically.

## Work log (append-only)

**2026-12-26 — Assessment review and environment**
- Profiled `data/companies.jsonl`: 50 records, 127 financial-year records, 72 litigation cases (40 defendant / 32 plaintiff), 4 winding-up petitions, 1 negative equity (`SYN-000451`), 11 latest net losses, 3 companies with no financial years.
- Decision: lightweight local environment (uv-managed CPython 3.14.9 in `.venv`, direct `uvicorn` viewer) because Docker/just were unavailable. Viewer verified at `http://127.0.0.1:8000`.
- Model/version: local `unsloth/Muse-Glimmer-1.5-30B-GGUF` through an OpenAI-compatible endpoint. The code also supports primary/fallback endpoints, including Ollama and llama.cpp; no API key is recorded in the repo.

**2026-12-26 — Pilot and prompt decisions**
- First 10 pilot (indices 0–9, `runs/pilot10_bullets.jsonl`): 10/10 old-format summaries; two outliers at 297/287 words. This is a development artifact, not the final format; it has been moved out of `summaries/` for a clean final output.
- Rated sample: indices 10–29. A 12-company partial was copied into `2612261.jsonl`, then the run resumed for the remaining 8. At last check the file had 18/20; two companies remained.
- User correction: ignore the 120–180 action-plan limitation. Keep summaries short, concise, relevant and essential. Set 120–200 words target, 200–240 acceptable, 250 hard cap. Updated `summarizer.py` and `evaluator.py`; summaries over 250 must be regenerated.
- Observations: six summaries in the 18/20 file exceed 250 words — SYN-000397 (277), SYN-000510 (253), SYN-000640 (253), SYN-000657 (252), SYN-000677 (268), SYN-000785 (252). Evaluator “amount not found” warnings are mostly false positives: the figures exist in the full fact set but not in the narrower `factMoneyValues` list.

**2026-12-26 — Tooling and operational tests**
- Fallback: primary endpoint refused, fallback mock returned a 246-word SYN-000381 brief; 1/1 completed with 0 warnings, raw record `backend: fallback`.
- Watcher: offline exit 3; complete output exit 0 with no rerun; partial 3/10 + mock backend → 10/10 exit 0; late backend start → offline then online then 10/10 exit 0.
- Auto-output: `main.py --auto-out` created `2612261.jsonl` then `2612262.jsonl`; watcher with `--limit 1` reused the latest date file and exited 0; watcher without `--limit` reported `0/50` and exit 3 when the backend was refused.
- Output naming: `output_naming.py` implements `YYMMDD1`, `YYMMDD2`, … and counts non-empty lines in `data/companies.jsonl` (50). Watcher default total is 50; `--auto-out` reuses today’s latest date file for resume.

**2026-12-26 — 20-company status and next steps**
- `summaries/2612261.jsonl`: 18/20 at last check, indices 10–29. Two companies remained when the log was last read.
- **20/20 check:** the run completed; `summaries/2612261.jsonl` now has 20 unique summaries, all with rating lines, but six exceed 250 words (SYN-000397 277, SYN-000510 253, SYN-000640 253, SYN-000657 252, SYN-000677 268, SYN-000785 252). A background regeneration (`proc_a78e9b868f98`) completed into `summaries/tmp2612261.jsonl` with the 250 cap; it kept the 14 compliant rows and rewrote the six. `scripts/check_summaries.py` and `scripts/prepare_summaries.py` were added for coverage/word-count checks and deterministic ordering.
- **Plan/result:** when regeneration completes, validate tmp 20/20/≤250/0 format errors, swap/reorder it as the final `2612261.jsonl`, remove tmp, and update this log with final counts. The pilot and pre-resume partial files have been moved to `runs/`, so `summaries/` contains only the clean final version in progress.
- **Final swap/validation:** `summaries/2612261_new.jsonl` was merged from the 14 kept rows plus the six regenerated rows (with `SYN-000640` overridden by the 214-word version), then renamed to `summaries/2612261.jsonl`; `summaries/tmp2612261.jsonl` was removed. Final check: 20/20, unique, no missing/extra IDs, 203–250 words, no row over 250, all rating lines. `scripts/raw_warning_counts.py` reports 31 warnings across 13 rows, all amount/percentage “not found in source facts”; 7 rows are warning-free. `summaries/` contains only `2612261.jsonl`; the regeneration raw files/logs remain in `runs/` as evidence.
- Phase 6: full 50-company run deferred. Use `main.py --auto-out` or `watch_resume.py --auto-out`; the watcher defaults to all 50 records and date-based version files.
- **Phase 5 scope (2026-12-26):** per your correction, no three-experiment comparison. Kept the current structured-analysis plus validation/repair path as a single approach. 20/20 automated validation, six regenerations, final 203–250 words, 31 amount/percentage warnings across 13 rows; no separate baseline/structured/validation arms. You accepted this as the final phase-5 scope; no manual 10-company review or measured metrics. Phase 6 was completed later at 50/50 in `2612262.jsonl`; see the final entry below.

**2026-12-26 — Full 50 and reprocessing QA**
- `summaries/2612262.jsonl`: 50/50 unique summaries, indices 0–49, 176–250 words, no row over 250, all rating lines, zero hard audit failures. The 30 remaining companies were generated after the 20-company sample; 30 raw responses are in `runs/raw/2612262`. The 30-company continuation took 2,526 seconds (42 minutes).
- Audit: `scripts/audit_summaries.py` reports 66 soft warnings across 29 rows, all “amount/percentage not found in source facts”; 21 rows are warning-free. `scripts/raw_warning_counts.py` now includes the current raw folder and agrees at 66/29. `scripts/check_summaries.py` reports 50/50 with no extras/missing and no rows over 250; `validate_summaries.py` reports OK; resume reports 50 complete/0 remaining; the watcher exits 0 on the complete file; five unit/integration tests pass.
- `SYN-001158` was regenerated during QA to bring Financial performance from 5 bullets to 4; its 224-word version has 0 warnings. The corrected row was mirrored into `2612261.jsonl`, so the 20-company sample also passes the audit with zero hard failures.
- Reprocessing: `summaries/2612263.jsonl` second full pass started; 7/50 complete (SYN-000029, 067, 148, 165, 217, 267, 282) before SYN-000286 hit `WinError 10061` (LLM endpoint refused). The watcher is retrying every 60 seconds and will resume automatically. `2612262.jsonl` remains the complete final until the second pass finishes.
