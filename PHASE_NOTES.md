# Phase 1 — Understand the assessment

**Date:** 2026-12-26  
**Repo:** `gyferlim/ds-take-home` (fork of `OneCreditMY/ds-take-home`), branch `main`, commit `7461e07`  
**Status:** Assessment review and data profiling complete. Environment setup not run: `uv`, `just`, and `docker` are not installed in this environment.

## Phase status (2026-12-26)

| Phase | Status | Evidence / note |
|---|---|---|
| 1. Understand the assessment | Complete | README, repo/viewer, submission requirements, data profile, output format, lightweight environment |
| 2. Define summary quality | Complete as a rubric | Four-section rating format, financial/litigation/concerns criteria, automated evaluator; no human-labelled benchmark yet |
| 3. Build the data pipeline | Complete | Modular loader/validator/financial/company analysis, summarizer, evaluator, main orchestration |
| 4. Integrate the LLM | Complete | Real model, configurable endpoints/fallback, retries, raw responses, 20-company output |
| 5. Evaluate and improve | Partial — accepted scope | Automated validation/repair on 20/20; **no three experiments**; no manual 10-company review or measured accuracy/coverage/hallucination/risk/consistency/readability (accepted 2026-12-26) |
| 6. Generate all summaries | Complete | 50/50 in `summaries/2612263.jsonl` (indices 0–49); `2612262.jsonl` is the first full run; 20-company sample `2612261.jsonl` retained |

Per your 2026-12-26 correction, phase 5 does **not** use three experiments. The current approach—structured facts plus validation/repair—is kept as the single evaluation/improvement path. You accepted this as the final phase-5 scope; it is partial against the original action plan because the manual 10-company review and the accuracy/coverage/hallucination/risk/consistency/readability measurements were not done.

## 1. Assessment and submission requirements

- Assessment version **2026.11** (`ds-v2026.11`); 50 synthetic company records; 6–8 hours; solutions in Python.
- Deliverable: a public repo built from the template, summaries in `summaries/<version>.jsonl`, a top-level `CASE_STUDY.md` with the four specified headings, and a submission form linking the repo and résumé.
- The viewer is a FastAPI backend plus one HTML page. It reads `summaries/*.jsonl`, renders Markdown (headings, lists, tables, bold/italic), and can compare two versions side by side. It never calls a model.
- The viewer accepts duplicate registration numbers (last line wins) and records invalid JSON lines, but it does **not** enforce one summary per company or non-empty summaries. A separate validator is needed for the assessment requirement.

## 2. Data profile

**File:** `data/companies.jsonl` — 50 non-empty lines, 275,192 bytes, SHA-256 `4000b9537ce34c266e4d9aae2088a26c326f530297adfab1a829d7549932695d`.

**Coverage**

| Dimension | Finding |
|---|---|
| Records | 50 / 50; all have the same five top-level keys |
| Financial years | 38 companies with 3 years (2022–2024), 5 with 1 year (2024), 4 with 2 years (2022 and 2024), 3 with 0 years; 127 year-records total |
| Directors | 177 total; 2–5 per company (2: 13, 3: 12, 4: 10, 5: 15) |
| Shareholders | 134 entries; 1–4 per company (1: 6, 2: 14, 3: 20, 4: 10) |
| Former names | 5 companies with one former name each |
| Corporate shareholders | 8 company entries across 8 companies; 126 individual entries |
| Share percentages | Sum to 100 for every company (one float is 100.00000000000001) |
| Company status | 48 Active, 2 Winding up |
| Company type | All 50 “Private limited company” |

**Litigation**

- 72 cases total. 32 companies have no cases; the rest have 1–8.
- Roles: 40 defendant, 32 plaintiff.
- Statuses: Settled 19, Pending 19, Withdrawn 13, Judgment entered 11, Dismissed 10.
- Types: Debt recovery 27, Breach of contract 17, Tenancy dispute 11, Winding-up petition 8, Construction dispute 5, Employment claim 4.
- 4 companies have at least one winding-up petition; 9 companies have 5+ cases; 2 companies have “Winding up” status.

**Audit and data quality**

- 127 audit records: 124 “Unqualified”, 2 “Disclaimer of opinion”, 1 “Unqualified with material uncertainty on going concern”.
- Non-unqualified records are historical, not necessarily latest:
  - `SYN-000217` — FY2023: Disclaimer of opinion
  - `SYN-000545` — FY2022: Unqualified with material uncertainty on going concern
  - `SYN-001569` — FY2022: Disclaimer of opinion
- Latest-year audit opinion is unqualified for every company, so a latest-year-only check would miss these historical qualifications.
- Structural nulls, not random missing data: `daysInventoryOutstanding` and `inventoryTurnover` are null in 34 of 127 year-records (zero inventory); `taxEfficiencyRatio` is null in 33 (zero tax expense).
- Data is as of 31 December 2025; all figures are RM (README), names/audit firms are placeholders, and everything is synthetic.

**Notable records**

- `SYN-000451` — negative equity (−18,522) and latest net loss.
- 11 companies have a latest-year net loss.
- 3 companies have no financial years: `SYN-000302`, `SYN-000333`, `SYN-001203`.
- 5 companies have one year: `SYN-000802`, `SYN-001158`, `SYN-001294`, `SYN-001298`, `SYN-001560`.
- 4 companies have non-contiguous years (2022 and 2024 only): `SYN-000286`, `SYN-000397`, `SYN-001253`, `SYN-001970`.
- 2 companies have “Winding up” status: `SYN-000545`, `SYN-001212`.
- 4 companies have a winding-up petition: `SYN-000286`, `SYN-000545`, `SYN-001212`, `SYN-001389`.
- 9 companies have 5+ cases: `SYN-000267`, `SYN-000286`, `SYN-000397`, `SYN-000545`, `SYN-000640`, `SYN-000677`, `SYN-001212`, `SYN-001389`, `SYN-001970`.
- 24 records carry at least one flag above; several overlap.

## 3. Confirmed output requirements

- `summaries/v1.jsonl` (or another version name), one JSON object per line:
  `{"registrationNumber": "SYN-000029", "summary": "Markdown summary"}`.
- One non-empty summary per registration number; 50 unique IDs; no extras; valid JSON; no duplicates in the final file.
- Summary may use Markdown; the viewer renders headings, lists, tables, bold/italic. The action plan’s 120–180-word target is a style target, not a schema field.
- The repo currently has only `summaries/.gitkeep`; no `v1.jsonl` and no `CASE_STUDY.md`.
- Submission: public repo, summaries, `CASE_STUDY.md`, and the submission form with repo + résumé links.

## 4. Action-plan changes (approved)

1. **Environment setup:** `uv`, `just`, and `docker` were not installed. Option B was chosen: lightweight local environment, direct viewer, defer Docker/`just`. The final setup used `uv` installed into `.deps`, a uv-managed CPython 3.14.9 `.venv`, and direct `uvicorn`; `just`/`docker` remain unused.
2. **Add a summary validator** (script/test) that enforces 50 unique non-empty registration numbers, valid JSON, and no extras; the viewer alone is insufficient.
3. **Extend lint/test scope.** The repo has no tests or CI, and `pyproject.toml` limits Ruff/Pyrefly to `app/**/*.py`. `just lint` will not check new pipeline modules. Add root Python to lint/format scope and add pytest tests for loader, validator, financial calculations, and LLM response validation.
4. **Use all years for audit opinions**, not just the latest, so the three historical non-unqualified records are visible.
5. **Use the `company-financial-insight` skill** as the analysis standard for deterministic financial, governance, and litigation facts; keep the LLM for explanation. It already encodes plaintiff/defendant and unresolved/resolved distinctions.
6. **Treat 120–180 words as a target**, not a hard schema field; add a validator warning if summaries fall outside a reasonable band.
7. **Phase 1 timing:** 45 minutes is tight if environment installation is required. Consider 60 minutes or defer setup to a separate step.

## 5. Decisions recorded

- **Environment:** Option B — lightweight local venv/direct viewer; Docker/`just` deferred.
- **Changes:** 2–6 approved (summary validator, extended lint/test scope, all-years audit opinions, `company-financial-insight` skill, 120–180 words as a target).
- **Pilot:** first 10 companies in dataset order to check runtime; output should be a pilot version, not the final `v1`.
- **Notes:** `PHASE_NOTES.md` is kept in the repo as a working note.

## 6. Phase 1 execution record (2026-12-26)

**Status:** Done for assessment review, data profiling, output requirements, and lightweight viewer startup. `just setup`/`just up` were not run because `just`/Docker are unavailable; the approved lightweight path was used instead.

**Actions / evidence**
- Installed `uv` 0.14.0 into `.deps/bin` with the system pip.
- Created `.venv` with uv-managed CPython 3.14.9 (`C:\Users\user\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe`).
- Installed `fastapi 0.168.5`, `pydantic 2.14.4`, `uvicorn 0.58.0` into `.venv`.
- The Hermes tool Python on PATH has restricted DLL access: importing `pydantic_core` from the Hermes env failed with `Access is denied`. Running the venv interpreter with a sanitized environment (`PYTHONPATH` empty, `VIRTUAL_ENV` set) fixed it.
- Started the viewer at `http://127.0.0.1:8000` (PID 20708 at check time).
- Verified: `GET /` → 200 HTML; `GET /api/companies` → 200 with 50 records; `GET /api/summaries` → 200 `[]`; `GET /api/summaries/v1` → 404 (no summary file yet).
- Restart command from a normal shell: `.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`

**Artifacts**
- `PHASE_NOTES.md` (kept in repo, as requested).
- `.venv/`, `.deps/`, `viewer.log` (working artifacts; `.deps/` and `viewer.log` added to `.gitignore`).

**Gaps / next**
- `just` and Docker remain unavailable; `just lint` scope is not yet extended. The summary validator is implemented in `validator.py` and `validate_summaries.py`.
- Next: phase 2 quality criteria, then the real first-10 pilot with an LLM provider/key.

## 7. First-10 pipeline dry run (2026-12-26)

**Built:** `loader.py`, `validator.py`, `financial_analysis.py`, `company_analysis.py`, `summarizer.py`, `evaluator.py`, `main.py`, and `validate_summaries.py`.

**Dry run command**
`.venv\Scripts\python.exe main.py --limit 10 --out summaries/pilot10.jsonl --dry-run`

- 10/10 summaries; 0 validation errors.
- Warnings: 88–137 word counts (outside the 120–180 target) and the dry-run/template marker. No numeric mismatches after fixing ownership-percentage formatting and negative-amount parsing.
- Timing: analysis 0.011s; generation 0.011s (template, no LLM); write 0.003s; validate 0.059s; total 0.106s for 10.
- `validate_summaries.py --input summaries/pilot10.jsonl --expected-count 10` → OK.
- Spot checks: `SYN-000165` FY2022 gross margin 21.84% and 1 plaintiff case; `SYN-000451` latest equity −18,522 and PAT −275,562; `SYN-000302` has no years and `latest is None`.
- Validator negative test: duplicate ID, empty summary, and wrong expected count all produce exit 1 with clear errors.
- Real mode without an API key/model exits 2 with a clear message. The real HTTP path was checked with a local mock server (2/2, ~0.27s generation, correct registration IDs), but the mock text was generic, so that is not a quality test.

**Next**
A real first-10 pilot needs an LLM provider, model, and API key. Then measure per-call latency, token use/cost, and summary quality; decide whether 10 is enough before all 50.

## 8. Real LLM setup and max-token fix (2026-12-26)

- `.env` contains `LLM_BASE_URL`, `LLM_MODEL`, and `LLM_API_KEY` (values not printed here). `main.py` now loads `.env` automatically without overriding real environment variables.
- The `.env` model `glimmer15` is an alias with different load settings and returns HTTP 409 `model_settings_mismatch`. It was switched to the fully loaded model ID `unsloth/Muse-Glimmer-1.5-30B-GGUF`, which returns HTTP 200.
- `max_tokens` was raised from 500 to **5000**, and the HTTP timeout from 90 to **300** seconds. `LLM_MAX_TOKENS` / `--max-tokens` now controls it.
- A first 3-company chunk with the old 500-token limit returned reasoning-only responses (`finish_reason: length`, “model used its whole output allowance…”), 38–58s per company. This confirmed the 5000-token fix is necessary.
- Two full-10 background runs exited 1 under the old 500-token/90s settings: one left a single 58-word reasoning-only line, and the 5000/90s chunk retry timed out after three 90s attempts. These are preserved as failures, not usable summaries.
- Real one-company tests with 5000/300 and low reasoning:
  - `SYN-000029`: 275 words, 0 errors, 2 length warnings, 100.81s. High quality but overlong; this used the old prompt.
  - `SYN-000067`: 178 words, 0 errors/warnings, 188.30s. After adding a hard 180-word limit to the prompt, the length target was met.
- User feedback set the length rule: **120-250 words target, 250-275 acceptable, >275 warning**; summaries must use **bullet points**.
- The first full-10 bullet run was restarted after the old paragraph prompt. It is at 2/10 after ~90s: `SYN-000029` 274 words, `SYN-000067` 252 words, 0 errors, 2 warnings each (details to confirm in final evaluation), 68.85s and 60.88s. Output: `summaries/pilot10_bullets.jsonl`; raw: `runs/raw_bullets/pilot10_bullets`.
- The earlier full-10 run (`pilot10_real.jsonl`) was killed after 2 companies because it used the paragraph prompt.

## 9. Pilot interruption and resilience fix (2026-12-26)

- The bullet run reached **7/10**, then failed with `WinError 10061` (connection refused) on `SYN-000286`; the LLM server at `192.168.8.31:8080` was no longer reachable (`curl` returned HTTP 000). The process exited 1.
- Because the old code wrote output/raw files only after all companies, no `pilot10_bullets.jsonl` or raw files were saved. The 7 completed results exist only in the log.
- Completed timings: `SYN-000029` 274 words/68.85s; `SYN-000067` 252/60.88s; `SYN-000148` 268/82.98s; `SYN-000165` 267/59.76s (3 warnings); `SYN-000217` 271/63.84s; `SYN-000267` 327/90.32s (6 warnings, above the 275 cap); `SYN-000282` 268/62.78s.
- `SYN-000267` exceeded the 275-word cap, so a one-shot correction retry was added in `summarizer.py`.
- `main.py` now writes the output JSONL and raw files after **every** company, so a later failure preserves completed work. Next step: restart the local LLM server, then rerun; the run should resume/save incrementally.

## 10. Resume/watchdog behaviour (2026-12-26)

- `main.py --resume` reads the existing output, skips registration numbers already present, preserves those rows when writing, and exits 0 with “Nothing to do” if all selected summaries exist. It does not call the LLM for completed companies.
- `watch_resume.py` checks the backend every **300 seconds** via `GET /v1/models`, requires the configured model to be listed and loaded, then runs `main.py --resume`. It exits when the output reaches the requested count.
- Tested: a complete 10/10 output made `main.py --resume` print “10 already complete; 0 remaining” / “Nothing to do” and exit 0; the watcher printed “COMPLETE: 10/10” and exited 0. With the backend down, the watcher logged the timeout and exited 3 under `--once`.
- The real watcher is running on `summaries/pilot10_bullets.jsonl` with a 300-second interval. It currently sees 0/10 and the backend is down; when the backend returns, it will process all 10 (the earlier seven were never saved) and save incrementally. If the output later reaches 10/10, it will stop without rerunning.
- Resume validation fix: expected IDs are captured before filtering, so pre-existing rows are not flagged as extras. Mock end-to-end test: 3/10 complete + mock backend → 7 processed, 10/10, exit 0.

## 11. Any-loaded-model selection and watcher tests (2026-12-26)

- `watch_resume.py` now queries `/models`, ignores the configured model if it is not loaded, and uses any loaded non-image text model (preferring `LLM_MODEL`), logging the choice. This handles a server restart that loads a different model.
- Test matrix: offline `--once` → exit 3; complete 10/10 → exit 0 with the output hash unchanged; 3/10 + mock backend → 7 processed, 10/10, exit 0; late backend (offline at t=0, mock server started at t=7s, interval 5s) → offline logs, then 10/10, exit 0.
- Real run: after killing a duplicate `main.py`, the watcher was restarted with the updated logic. At 07:34:24 it saw 3/10, backend online, selected `unsloth/Muse-Glimmer-1.5-30B-GGUF`, and is processing the remaining 7.

## 12. Rating format and 20-company batch (2026-12-26)

- New prompt requires exactly four sections: **Business and control**, **Financial performance**, **Litigation**, **Concerns and further investigation**. The last three start with a rating line.
- Financial: `Rating: X (Label)` with A Healthy, B Okay, C Marginal, D Bad. Missing financial data defaults to C (Marginal).
- Litigation: `Rating: None` and no bullets when there are zero matters; otherwise `Rating: Yes: X`, where X is the total matter count from the facts, then bullets.
- Concerns: `Rating: require` or `Rating: insignificant`, then bullets.
- `evaluator.py` now warns on missing/invalid ratings and flags a `Yes: X` count that does not match the facts’ total litigation count.
- Test on SYN-000381: 229 words, 0 warnings, correct rating lines. It included “Kota Kinabalu, Kedah” although the profile state is Kedah; added a prompt constraint to use profile state/industry exactly and not add a city/jurisdiction.
- Background run started for indices 10–29 (`summaries/rated20.jsonl`, `runs/raw_rated20`, log `runs/logs/rated20.log`); it saves incrementally after each company.
- Correction: zero litigation must still include a bullet/info line (“No litigation matters are on file…”), not just `Rating: None`. `evaluator.py` now warns if the zero-matter section lacks a bullet or a no-matters statement. The 20-company run was restarted from scratch with the corrected prompt; SYN-000381 now outputs 246 words, 0 warnings, with the zero-litigation info bullet.

## 13. Credential config file and LLM fallback (2026-12-26)

- Added `.env.example` (copy to `.env` and edit) with primary and fallback variables, plus commented examples for OpenAI-compatible, Claude-via-OpenAI-gateway, Ollama, and llama.cpp/llama-server. `.env` remains gitignored.
- Added `llm_backends.example.md` with setup commands and fallback behavior for each backend.
- `main.py` now builds primary and fallback configs; it tries the primary per company, falls back on failure, switches to the fallback for the rest of the run after the first success, records `backend` (`primary`/`fallback`/`dry-run`) in raw items, and supports `--no-fallback`. Localhost/127.0.0.1 endpoints allow a blank key; `call_llm` omits the auth header when the key is empty.
- `watch_resume.py` now checks primary, then fallback, and selects the first backend with a loaded text model; it passes the selected base/key/model to `main.py`.
- Test: primary endpoint refused, fallback mock returned the SYN-000381 brief; `main.py` completed 1/1 at 246 words, 0 warnings, and the raw record had `backend: fallback`. The watcher logged `backend: online [fallback]` and completed 1/1 with exit 0. The watcher test used SYN-000029 (no `--start`) and a mock summary written for SYN-000381, so its 12 format warnings are expected; fallback selection and completion were correct.
- The 20-company rated run was at 6/20 at last check (`summaries/rated20.jsonl`).

## 14. Date-based output naming and 50-company watcher (2026-12-26)

- Added `output_naming.py`:
  - `next_output_path()` returns the first unused `summaries/YYMMDD<N>.jsonl` (e.g. `2612261.jsonl`, then `2612262.jsonl`).
  - `resolve_auto_output()` reuses today's most recent date-based output so the watcher can resume, otherwise creates `YYMMDD1`.
  - `count_records()` counts non-empty lines in `data/companies.jsonl` (currently 50).
- `main.py --auto-out` creates a **new** date-based output each run (next unused suffix). It prints `Auto output: ...`.
- `watch_resume.py --auto-out` reuses today's most recent date-based output for resume, or creates `YYMMDD1` if none exists.
- `watch_resume.py` default `--limit` is now `None`, meaning **all records in `--data` (`data/companies.jsonl`, 50 lines)**. It passes `--limit` to `main.py` only when explicitly set, and exits when `done >= total`.
- Tested: `count_records` = 50; `main.py --auto-out` created `2612261.jsonl` then `2612262.jsonl`; watcher with `--limit 1` reused `2612262` and exited 0 at 1/1; watcher without `--limit` reported `0/50` and exit 3 when the backend was refused.
- The 20-company pilot was stopped at 6/20; the final 50-company run is deferred per the user's instruction.

## 15. Clean final output, concise limit, and phase 6 (2026-12-26)

- The 20-company run (`summaries/2612261.jsonl`) was at 18/20 at last check. The development artifacts were moved out of `summaries/`: `runs/pilot10_bullets.jsonl` and `runs/rated20.jsonl`. `summaries/` initially contained only the clean 20-company file; later full/second-pass versions `2612262.jsonl` and `2612263.jsonl` were added.
- The user asked to ignore the 120–180 action-plan limitation and keep summaries short, concise, relevant and essential. The current rule is 120–200 words target, 200–240 acceptable, 250 hard cap. The prompt and evaluator were updated; over-250 drafts are now trimmed deterministically, not regenerated with another LLM call.
- **Final result:** `summaries/2612261.jsonl` is 20/20 unique, 203–250 words, no row over 250, and all rows have rating lines. Six over-long summaries were regenerated under the 250 cap at the time; `SYN-000640` was regenerated twice (first 251, then 214 after a two-correction loop was added to `summarizer.py`). `summaries/tmp2612261.jsonl` was removed; `summaries/` contains only the final version. `scripts/check_summaries.py`, `prepare_summaries.py`, `merge_summaries.py`, and `raw_warning_counts.py` document coverage, ordering, merging, and raw warning counts. Final raw warnings: 31 across 13 rows, all amount/percentage “not found in source facts”; 7 rows warning-free. These are mostly derived figures missing from the evaluator’s narrow `factMoneyValues` list; some still need fact-extraction review.
- Phase 6: the full 50-company run completed into `summaries/2612262.jsonl` (50/50, indices 0–49). The second full pass into `2612263.jsonl` completed 50/50 with 50 raw records: 175–249 words, 63 soft warnings across 28 rows, and zero hard failures. `2612263.jsonl` is the final reprocessed file; `2612262.jsonl` remains the first full run for comparison.
- Over-250 handling (2026-12-26): the old path sent an overlong draft back to the LLM for a correction pass (up to two extra calls). `summarize()` now calls the model once and trims the draft locally with `trim_summary()`, keeping the minimum 2/2/1/1 bullets and guaranteeing the 250-word cap. The prompt also tells the model to cut secondary detail before finishing. Tests cover both bullet removal and the word-trimming fallback.


