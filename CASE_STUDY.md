# Case Study Summary — Company Summarization System

**Objective:** Develop an AI-powered company due diligence system that transforms extensive corporate records into concise, structured summaries, helping OneCredit assess potential suppliers and business partners more efficiently.

## i. What a good summary is for this team, and why

The team evaluates companies before selecting them as suppliers or project partners. Each company record contains extensive information, including its business profile, directors and shareholders, up to three years of financial statements and ratios, and litigation records.

Reviewers need to determine within seconds whether a company warrants further investigation, rather than spending minutes examining every individual field.

A good summary should therefore be:

- **Decision-oriented.** Highlight factors that materially influence the risk assessment, including profitability, liquidity, cash flow, debt, going-concern and audit issues, litigation exposure, ownership concentration, and missing information.
- **Concise but sufficiently comprehensive.** Keep each summary below the strict 250-word limit. Use short sections and bullet points so reviewers can quickly scan the information while retaining the material figures and details needed for follow-up.
- **Conclusive where the data supports a verdict.** Financial performance receives an A–D rating (Healthy, Okay, Marginal, or Bad). Litigation is reported as `None` when there are no cases, or `Yes: X` with the total number of matters, followed by relevant plaintiff/defendant roles, resolution status, and claimed amounts. Concerns are classified as `require` or `insignificant`, with specific follow-up items identified.
- **Accurate and transparent about missing information.** Never invent figures, case outcomes, or conclusions. Missing financial data, audit opinions, and litigation records must be explicitly identified. Derived figures should be traceable to the original records.
- **Structured for comparison.** Consistent sections and rating lines make it easier to compare companies and evaluate the summarization system itself.

The team's primary bottleneck is reviewer attention, not data availability. Consistently presenting material facts and potential risks allows reviewers to triage companies faster and concentrate detailed due diligence where it matters most.

Ratings and counts provide an immediate assessment signal while retaining sufficient detail to support further investigation and maintain traceability.

## ii. What was built

A modular Python pipeline combining deterministic data processing with LLM-based summarization.

The system:

1. Parses company profiles, ownership structures, financial statements, and litigation records.
2. Calculates financial metrics and extracts relevant risk indicators using Python.
3. Uses an LLM to generate structured Markdown summaries.
4. Validates financial figures, litigation counts, formatting, and word limits.
5. Supports incremental processing, resume functionality, and primary/fallback LLM endpoints.
6. Provides a web viewer for reviewing and comparing different summary versions.

### Provider and models used

- **Dataset exploration:** Gemini reviewed the dataset to determine the data structure layout.
- **Action plan:** ChatGPT received the database structure in JSON and laid out the action plan.
- **Remaining tasks:** A self-hosted OpenAI-compatible LLM server performed the remaining tasks.
- **Final model:** `unsloth/Muse-Glimmer-1.5-30B-GGUF`. All 50 `runs/raw/2612263/*.json` records use `backend: "primary"` and that model ID.
- **Fallbacks:** Primary/fallback switching was tested with mock backends, but the final 50/50 run used only the primary model above.

### Summary format

Each company summary covers four areas:

- **Business and control:** Company profile, directors, and ownership.
- **Financial performance:** Profitability, liquidity, debt, and financial rating (A–D).
- **Litigation:** Case counts, parties, resolution status, and claimed amounts.
- **Concerns and further investigation:** Potential risks and recommended follow-up areas.

### Quality assurance

The system combines deterministic calculations with automated validation to reduce numerical errors and unsupported claims.

Validation covers:

- Factual consistency against original company records.
- Financial figures and litigation counts.
- Required rating lines and formatting.
- Summary completeness and word limits.
- Unique company registration numbers and dataset coverage.

The summaries target 120–200 words, with a strict maximum of 250 words.

**Deliverable:** `summaries/2612263.jsonl` is the final reprocessed 50/50 file: unique summaries, required rating lines, 175–249 words, zero hard failures. `2612262.jsonl` is the first full run retained for comparison; `2612261.jsonl` is the 20-company sample.

### Key engineering decisions

- Python handles numerical calculations; the LLM handles interpretation and summarization.
- Structured prompts enforce consistent output.
- Automated validation checks numerical claims against source facts.
- Incremental saving and resume support improve processing reliability.
- Multiple LLM backends provide operational flexibility and fault tolerance.

## iii. How you know whether it's good

I evaluate the system using multiple layers of evidence, covering data integrity, content quality, operational reliability, processing performance, and automated testing.

### 1. Deterministic analysis

**Modules:** `loader.py`, `financial_analysis.py`, `company_analysis.py`

The pipeline parses all 50 company records, calculates financial metrics, extracts governance and shareholding information, and builds a structured fact set covering litigation totals, parties, case statuses, and claimed amounts.

Keeping numerical calculations and counts outside the LLM reduces the risk of calculation errors and unsupported figures.

### 2. Schema and data coverage

The validator enforces valid JSON, unique and non-empty registration numbers, and rejects unexpected company IDs.

This ensures that generated outputs conform to the expected structure and cover the intended dataset.

### 3. Format and content validation

The evaluator and `audit_summaries.py` check for:

- Missing or invalid rating lines.
- Litigation counts that disagree with the original facts.
- Word counts outside the 80–250-word range.
- Deviations from the required bullet-point format.
- Monetary and percentage figures that cannot be matched to source facts.

Final validation confirmed for the reprocessed `summaries/2612263.jsonl` (the final deliverable):

- 50/50 unique summaries, indices 0–49, with no duplicates or unexpected records.
- All summaries contain the required rating lines.
- Word counts range from 175 to 249; no summary exceeds the 250-word limit.
- Zero hard validation failures.
- 63 soft amount/percentage “not found in source facts” warnings across 28 rows. The first full run `2612262.jsonl` has 66 warnings across 29 rows. These are mostly derived figures missing from the evaluator’s narrow fact list.
- Over-250 handling: drafts over 250 words are trimmed locally by `trim_summary()` (optional bullets removed, minimum 2/2/1/1 bullets retained) and are not sent back to the LLM for regeneration.

### 4. Operational and resilience testing

I tested the watcher under several scenarios:

- **Offline backend:** Exited with code 3.
- **Complete output:** Exited with code 0 without regenerating existing summaries.
- **Partial output with a mock backend:** Successfully resumed from 3/10 to 10/10.
- **Delayed backend availability:** Recovered after the backend came online and completed all 10 records.
- **Primary endpoint failure:** Successfully switched to a working fallback mock. The test completed 1/1 summary at 246 words with zero warnings, and the raw response correctly recorded `backend: fallback`.

Automatic output naming was also tested by generating `2612261.jsonl` and `2612262.jsonl`. The watcher correctly reported `0/50` when no processing limit was configured and reused an existing date-based output file during a 1/1 resume test.

The first full 50-company run completed successfully. A subsequent resume test confirmed idempotency: 50/50 records completed, zero remaining, and no unnecessary regeneration. The second full pass into `2612263.jsonl` also completed 50/50 with 50 raw records; its summaries differ from `2612262.jsonl`.

The watcher also exited successfully when given the completed output file. Five unit and integration tests passed.

The second full pass initially reached 7/50 before the endpoint had a text model loaded; after the model was loaded, the watcher resumed and completed 50/50 into `2612263.jsonl`. The watcher correctly handled the interruption and resumed automatically.

### 5. Processing performance

The first full 50-company run took approximately 80 minutes end to end.

Processing the remaining 30 companies took 2,526 seconds (approximately 42 minutes), with individual summaries taking between 45 and 200 seconds.

The second full pass was resumed after the model was loaded and completed 50/50; the final leg added 21 summaries in about 2,009 seconds (33.5 minutes), with 50 raw records for the full pass.

These results indicate that processing all 50 companies is practical with the current backend. However, batching or using a higher-quota endpoint could further reduce processing time.

### 6. Orchestration and fault tolerance

The orchestration layer ensures that all 50 companies can be processed without unnecessarily regenerating completed summaries.

It supports:

- Recovery from interrupted processing.
- Backend disconnections.
- Automatic switching between primary and fallback LLM endpoints.
- Automatic resumption when an LLM becomes available again.
- Skipping companies that have already been successfully processed.

The watcher checks backend availability every five minutes, attempts the primary endpoint followed by the fallback, selects an available text model, and resumes processing from the remaining companies.

### 7. Audit and automated testing

`scripts/audit_summaries.py` and the `tests/` suite provide repeatable quality checks.

The audit re-evaluates every summary against deterministic source facts, checks coverage, ratings, word counts, and bullet formatting, and distinguishes soft fact-lookup warnings from hard validation failures.

Five unit and integration tests cover output naming, duplicate and empty records, invalid formats, and the completed 50-company output.

## iv. What you'd do next, and how you'd keep improving it

Although the current pipeline successfully processes and validates all 50 company records, there is still room to improve the quality and reliability of the generated summaries.

My next steps would be:

1. **Measure factual accuracy.** Establish a manually verified reference set and measure factual accuracy, information coverage, and hallucination rates against the original company records.
2. **Compare summarization approaches.** Evaluate baseline prompts against structured preprocessing and improved prompts to determine which approach produces more accurate and useful summaries.
3. **Improve model performance.** Conduct manual reviews of representative companies, refine prompts, experiment with alternative models, and assess whether model fine-tuning offers measurable improvements.
4. **Strengthen risk detection.** Independently evaluate whether the system consistently identifies material financial, governance, and litigation concerns, including less obvious risk indicators.
5. **Improve processing efficiency.** Explore batching, parallel processing, and higher-quota endpoints to reduce processing time while maintaining output quality.

**Overall achievement:** Developed a reproducible AI-assisted due diligence pipeline that transforms complex corporate records into concise, structured, and reviewable company assessments. The system combines deterministic financial analysis, LLM-based interpretation, automated validation, and fault-tolerant orchestration to support more efficient company screening.
