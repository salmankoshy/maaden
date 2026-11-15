# FINAL_PLAN: Ma'aden final build (branch `final`, worktree `maaden-final`)

> Step 0 of execution copies this file verbatim to `docs/FINAL_PLAN.md`. Plan mode blocked writing it there directly. It is re-read before each item and ticked when the item is committed.

## Context

Public `main` = v0.1 + Tier 1 credit core. `credit-core` holds 22 unreviewed commits (Tier 2 Monte Carlo, Tier 3 A-H, overnight Q1-Q16, 175 tests). The final build integrates that work onto `final`, removes one known model artefact from the headline, fills the sourcing gaps, and produces the course deliverables (draft Nov 20, presentation Dec 2, final Dec 16). Nothing is pushed, tagged or merged; you review `final` afterwards.

## What exploration found (facts the plan rests on)

- `01d9947` and `6338797` have identical trees. `01d9947..credit-core` is 22 linear commits, no merges. All 22 carry `Co-Authored-By: Claude`; none has `Claude-Session:`; main has neither.
- Predicted conflicts: `README.md`, `results/credit.json`, `results/maaden_credit_model.xlsx` (first at f519793), `results/results.json`, `.gitignore` (first at 54b4ac0). `scripts/build_readme.py` probably clean.
- Credit-core's tip still has the stale "held flat, 2.45x" sentence in `build_readme.py`, `scripts/build_interview_qa.py:56`, `build_draft_report.py` and `slides_outline.md`. Main's fix must win everywhere.
- Fixed-cost assumption lives in one place: `src/credit_mc.py:36` (`sens`) and `:65-67` (`group_ebitda`). Consumers: `importance.py:14`, `disruption.py:58`, `run_overnight.py:95,176,207,364`.
- Only one test writes into the tree: `tests/test_v01.py::test_h_run_all_is_reproducible` (subprocess, twice). Paths come from `run_all.py:61`, `run_credit.RES`, `run_overnight.RES/FIG/TAB`.
- The four PLACEHOLDER rows are read by no code (asserted in `test_credit.py:43-51`).
- No `.venv` in this worktree. `python-pptx` is not in `requirements.txt`. System Python is 3.8 and fails.
- `docs/proposal.md`, `credit_memo.md`, `final_report.md` are empty on both branches.
- Docs disagree with each other in four places (1M-path zero-capex figures, 2,664 vs 2,686 frontier, IS rounding, Asian collar wording). Regenerating from JSON removes them.

## Decisions: where I disagree, and what you chose

| # | Decision | Status |
|---|---|---|
| 4 | Empirical pass-through as base | **Changed (your answer).** Regression is not identifiable: aluminium 0.65 [-0.32, 1.63] n=6; phosphate on DAP price x volume 1.52 [-2.13, 5.17] n=4; gold 0.83 [-0.05, 1.72] n=4. Slopes and CIs are reported as a finding. Pass-through `beta` becomes an axis on 0.5-1.0; 1.0 = fixed-cost stress. Slides and memo show 0.5 / 0.75 / 1.0 side by side. No single headline breach number. Cost-of-sales split from FY25 notes = further work. |
| 5 | Sukuk currency | **Changed (your answer).** Sukuk is USD (Note 35.6: 2 x USD 750m). Total debt 47.1% USD / 52.9% SAR; floating debt 36.0% USD / 64.0% SAR. Note 35.11 p.183 goes on your verify list. The eight amounts sum to 8,674.34, 0.02 off the stated 8,674.36; logged. |
| 1 | Zero real drift | **Changed (your answer).** Zero nominal drift, because the inflation row is a PLACEHOLDER. Logged as a small negative real drift, conservative. |
| 3 | Severance inside tau_eff | **Kept, with a caveat for you.** My understanding is the Saudi severance fee has an income-based part and a royalty part on mineral value. If so, treating all of it as income-based lets it fall to zero when profit does. I add a one-line sensitivity (severance held at FY25 level as a fixed charge) and list it as an open decision. I have not sourced this; treat it as a prompt to check. |
| 4b | `beta` applies to all three segments equally | **My default.** One common `beta` on the axis keeps the grid one-dimensional. Gold costs do not plausibly move with gold price, so I add one off-axis case: DAP and aluminium at `beta`, gold at 1.0. |
| 6 | Capex grid | Kept. Grid must extend down to 0 (currently 10,000-22,000) because the frontier sits at 0-8,000. Guidance 15,500 appears only as a marker. |
| 2, 7 | Thresholds, no placeholders | Agree. |
| - | Start prices | **Decided (note 1).** FY25 average prices stay the base, consistent with audited FY25 EBITDA and balance sheet. 2026 prices are a sensitivity in C6. |
| - | Rounded input | `group_ebitda` Q2-26 = 3,900 is a rounded headline and feeds v0.1 and the Q3 corporate resampling. Sourced, not a placeholder. Goes to Limitations. |

## Notes added after approval (Salman, 2026-11-13)

1. Start prices: FY25 average is base; 2026 prices are a sensitivity.
2. Q2-26 phosphate EBITDA 1,230 SAR m and DAP production 1,230 kmt both verified against the release p.1. Coincidence, not an error. Removed from the verify list.
3. `source/` is present in this worktree (integrated_report_2025.pdf, maaden-annual-report-2025.pdf, maaden-q2-2026-report.pdf, rel_q1_26_usd.pdf, rel_q2_26_sar.pdf, input CSVs). The audit in G must check inputs against these PDFs.
4. This file is committed. Re-read before each item; tick items as committed. Stop after FINAL_REPORT.md.

## Ordered items

Effort is agent working time. Total about 14-17 hours.

### 0. Setup (0.5 h)
- [x] Copy plan to `docs/FINAL_PLAN.md`. Create `.venv` (Python 3.13 from the `maaden-credit` base interpreter), install pinned `requirements.txt`.
- Accept: `.venv/Scripts/python.exe -m pytest` gives 37 passed on untouched `final`.
- Risk: pip needs network. Fallback: run with the `maaden-credit` venv interpreter read-only and say so.

### A. Integrate (1.5 h)
- [x] `git cherry-pick` the 22 commits oldest first. ~~After each, amend the message with the two trailer patterns removed.~~ **Changed (option a, 2026-11-13):** trailer removal was blocked by the auto-mode safety check, so messages are kept as-is; Salman strips trailers with a rebase after item I. Conflicts resolved with `git restore --theirs` for generated files and README; `.gitignore` merged by hand; `build_readme.py` auto-merged with main's changes intact.
- Conflict rules:
  - `README.md`: take credit-core's, then restore main's guidance sentence and `## AI assistance`.
  - `build_readme.py`: keep main's `gap`/`gap_5` and AI block, add credit-core's sections.
  - `results/*.json`, `.xlsx`: take credit-core's; regenerated in item C anyway.
  - `.gitignore`: keep both `.claude/` and `docs/ai_transcripts/`.
- [x] One follow-up commit: purge the "held flat / 2.45x" forecast from `build_interview_qa.py`, `build_draft_report.py`, `slides_outline.md`.
- Accept: 22 + 1 commits on `main..final` (plus the plan commit); trailer check deferred to Salman's rebase; `git diff credit-core final` shows only the listed main-side differences; `main`, `credit-core`, tags unchanged (hashes recorded before and after); 175 tests pass.
- Deviation to note: pytest is run once at the end of the cherry-pick sequence, not 22 times. The picked commits were green on credit-core, and running tests dirties `results/` until item B.
- New commits I author carry no Claude trailers, matching your instruction for `main..final`. The README AI-assistance section stays.

### B. Tests stop writing into the tree (1 h)
- [x] `run_all.py`, `run_credit.py`, `run_overnight.py` take `--out-dir` (default `results/`). `test_h` passes `tmp_path` twice and compares.
- [x] Fix the xlsx save timestamp to a constant from assumptions (`price_anchor_date`) so repeated runs match on cell values.
- Accept: `git status --porcelain` is empty after a full `pytest` on a clean tree; new test asserts this by hashing `results/` before and after.

### C. Pass-through axis and full re-run (4 h)
- [x] C1 inputs. Append rows: `credit_passthrough_grid` (0.5..1.0 step 0.1), `credit_passthrough_report` (0.5, 0.75, 1.0), `passthrough_calib_quarters`, capex grid low = 0, the eight debt instrument rows (amount USD m, currency, Note 35.11 p.183, note "supplied by Salman, verify"), derived `floating_usd_share`. Extend `scripts/check_inputs.py`: instruments sum to principal within tolerance. **Done:** the USD shares are computed in `credit.debt_currency` rather than stored as a derived row. `check_inputs.py` checks instruments vs total, total x peg vs principal, and Note 46.1.2 fixed + variable. Added: Note 46.1.2 rows (fixed/variable borrowings, no swaps held); the floating share now comes from them (decisions 53), so SIDF is fixed and the floating split is 57.8% SAR / 42.2% USD, not 64/36.
- [x] C2 `src/passthrough.py`: per-segment OLS of quarterly EBITDA on realized price x production x FX, slope with t-interval, n, R2, both the price x volume and price-only specs. Output to `credit.json` under `passthrough_regression`. Reuse the logic in `scripts/al_margin_diag.py`.
- [x] C3 `credit_mc.load_model(beta=...)`: `sens = beta * rev_sens`; keep `rev_sens` separately. Disruption keeps using `rev_sens` (lost revenue, costs fixed, documented severe end). Collars keep `q_fx`.
- [x] C4 Tier 2, Tier 3 C/E, and Q2-Q13 loop over the report set {0.5, 0.75, 1.0}; the Tier 2 breach-vs-capex surface uses the full grid. Results keyed `by_beta["0.50"]` etc. `beta = 1.0` must reproduce credit-core's numbers exactly. **Done:** beta = 1.0 reproduces credit-core exactly (checked key by key) except, on purpose: Tier 1 rate shock, Q11 and Q12 (floating share, decisions 53) and Q10 (12-month mean added, decisions 49). Tier 3 regression sensitivity runs per beta; input diagnostics and output analysis stay at 1.0 (they describe inputs and the estimator).
- [x] C5 Fill the CI gaps found: frontier s* gets an interval (s* at LCB and UCB of p), funding-gap and volatility-attribution rows get pair-mean CIs, Q6 shares get CIs. **Done:** Tier 2 frontier reports s* at UCB, point and LCB; zero-hit proportions everywhere carry the rule-of-three bound (decisions 54), which fixes the volatility-attribution [0, 0]. The Q6 2020-22 share is a count of realized months inside a simulated band and is reported as a count, without a CI.
- [x] C6 Sensitivities, one table each: 2.5x threshold, 10% limit, OU, start from Oct-26 prices, gold at beta 1.0, severance as fixed charge. **Done:** 2.5x threshold and 10% limit in every block; OU at each beta (Q5); start from 2026 prices, gold at 1.0, severance fixed under `passthrough.sensitivity`.
- [x] C7 Regenerate all figures, tables, Excel sheets, README. **Done:** plus Excel Pass-through sheet and three new figures (`credit_passthrough.png`, `credit_passthrough_regression.png`, `credit_frontier_by_passthrough.png`).
- Accept:
  - Test: `beta = 1` equals the old `group_ebitda` to 1e-9; `beta = 0` gives zero EBITDA variance; breach probability is monotone non-decreasing in `beta` on common draws.
  - Zero-capex P(breach 3.0x) reported at each `beta` with CI, with the mechanism stated (denominator volatility scales with `beta`). I report whatever comes out; I do not assert in advance that it falls below 5%.
  - Every number in a table or figure carries a CI or is marked deterministic.
  - No literal financial inputs added to `src/`; move the ones found (`run_overnight.py:75,109,454`, `credit_xlsx.py:230`, `overnight_plots.py:34`) into assumptions.
- Risk: runtime triples (about 11 minutes for `--full`). Acceptable. If over 30 minutes, the 1M-path edge runs stay at beta 1.0 only.

### D. Disruption citations (1 h)
- [x] Web search for dated, sourced events: Hormuz (1984-88 tanker war, 2019 incidents), Red Sea / Bab el-Mandeb (2023-24 diversions, with duration and traffic-drop figures), Gulf port or plant outages affecting Ma'aden if disclosed. Each row: event, dates, duration, measured effect, URL, date retrieved, into `inputs/disruption_events.csv`, and mapped to the grid cell it motivates in `decisions.md` section 15. **Done:** four events in `inputs/disruption_events.csv`; 12-month mean added; mapping in decisions 49.
- Accept: every grid parameter either maps to a cited event or is labelled "scenario, no citation". URLs fetched and quoted, not recalled. If web access fails: `docs/TODO_citations.md` with the exact searches to run.
- The grid stays a scenario grid. Citations justify ranges; they are not a frequency calibration.

### E. interview_qa Q17 (0.5 h)
- [x] Search for the Moody's rating action and PIF stake. If a primary or reputable source is found, add input rows with URL and rewrite Q17 from them in `build_interview_qa.py`. If not, the answer says "unsourced" and drops the Baa1/baa3 explanation. **Done:** Argaam (secondary report of the Moody's affirmation) and FY25 FS p.174 for the PIF stake (63.78%, not 65%).
- [x] Same pass for the other unsourced claims: covenant non-disclosure (cite Note 35.13), "mostly SAR" (replace with the new split), the 3.75 peg (cite SAMA). **Done:** also the swap position: Note 46.1.2 says no swaps were held at 31-Dec-25.
- Accept: no rating, ownership or peg statement in `interview_qa.md` without a source line or the word "unsourced".

### Rate model (inside C, 0.5 h)
- [x] Try FRED's Saudi 3-month interbank series via `scripts/fetch_fred.py`; if available, commit the snapshot and report the SAIBOR-SOFR spread history. Vasicek stays fitted on SOFR either way. Peg rationale in `decisions.md`: fixed SAR/USD forces SAMA policy rates to track the Fed, so SOFR captures the common factor; the spread is the unmodelled residual. Applies to the 64% SAR floating share; the 36% USD share is SOFR directly. **Done:** FRED returned 404; no snapshot. Peg rationale in decisions 46.
- Accept: `run_all.py` still never fetches.

### F. Deliverables (4 h)
All numbers are injected by generator scripts from `results/*.json`; a test resolves every cited key.
- [x] `docs/draft_report.md`: marked DRAFT; five course sections; each number followed by its JSON key; results shown at beta 0.5 / 0.75 / 1.0.
- [x] `docs/final_report.md`: design decisions, challenges, what I learned, next steps, how the software works, alternatives and trade-offs, experiments, are results realistic, what experiments taught me, fit to class and IEOR (build plan section 5), How to run. Proposal promises table: backtest coverage (below the 90% target, stated), K-S and Lilliefors, exponential vs triangular, regression sensitivity, subset selection, pilot n0 = 100, CIs.
- [x] `docs/credit_memo.md`: two pages, committee format, numbers from results only.
- [x] `slides/presentation.pptx`: 9 slides via `scripts/build_slides.py` (python-pptx added to requirements, pinned). One claim and one figure per slide. Last slide poses the ending, does not give it.
- [x] `docs/video_script.md`: 10 minutes, labelled sections with durations, spoken register. Test rejects em dashes, semicolons, colons and parentheses in spoken lines.
- [x] README: "What's built" table with honest status, regenerated.
- [x] `docs/decisions.md`: new sections for pass-through axis, debt currency, drift, severance caveat, rate proxy, out-dir; every existing section checked for a plain-language reason.
- Accept: tests pass for key resolution, section headings, DRAFT marking, script punctuation; `.pptx` opens with python-pptx and has 8-10 slides each with one picture; no doc contains "PLACEHOLDER"-sourced numbers or the held-flat forecast.
- Prose is first-draft and flagged as such; the first-person sections (what I learned, challenges) are written from the repo record and marked for you to rewrite in your own words.

### G. Independent audit (1.5 h)
- [x] Fresh subagent, no context beyond the repo path and the build-plan audit prompt. Scope: inputs vs sources (internal consistency and any PDFs present in `source/`), CI methods (pair means, paired CRN, any iid formula on antithetic data, IS and backtest exceptions), placeholder leaks, claims vs code, SAR m vs USD units.
- [x] Fix findings under about 20 minutes each; the rest go to Limitations in both reports with the auditor's wording. **Done:** 15 findings; F6 fixed, F1/F3/F5/F8/F9 partly fixed (claims corrected, filing-calibrated case added), the rest listed in final report Limitations and the memo. Dispositions in `docs/AUDIT.md`.
- Accept: `docs/AUDIT.md` holds the raw findings and a disposition per finding (fixed with commit, or listed as limitation).
- `source/` is present (note 3): the auditor checks every sourced row it can locate against the PDF page cited and reports matches, mismatches and rows it could not locate.

### H. Reproducibility (0.5 h)
- [x] `git clone` branch `final` into the session scratch directory, fresh venv, `pytest`, `run_all.py --full`. **Done:** all JSON, CSV and xlsx identical (excluding `git_hash`); 6 PNGs had a stale title label in the repo and were refreshed from the clone; rerun at 57c97ea also identical. Details in `FINAL_REPORT.md`.
- Accept: every JSON and CSV identical to the committed ones excluding `git_hash` and timestamps; PNG hashes compared and reported; xlsx compared by cell values. Differences listed, not hidden.

### I. FINAL_REPORT.md (0.5 h)
- [x] What changed vs credit-core; headline numbers with CIs at the three betas; open decisions; your checklist (verify inputs against PDFs including Note 35.11, open the Excel file once, rewrite first-person prose, record video, export transcripts, submit, tag).
- [x] Update `CLAUDE.md` current-phase line.

## Hard rules carried into execution
Work only in this folder (plus the scratch clone for H). No push, tag, branch switch, reset or delete. Inputs only from `inputs/` and `source/` with source and page; web-sourced rows carry URL and retrieval date. No literals in `src/`. Seed 42. CI on every simulation estimate. NumPy exponential uses scale = mean. Commit only with pytest green. Three failures on an item: log in `FINAL_REPORT.md` and move on.

## Risks
| Risk | Mitigation |
|---|---|
| Cherry-pick conflicts beyond the five predicted | Rules above; if a commit cannot be resolved in three tries, stop and report rather than skip, since later commits depend on it |
| Results at beta 0.5 still show no feasible capex at the 5% limit | Reported as is. The story becomes "the answer depends on a cost input the filings do not give" |
| Web access blocked for D, E, SAIBOR | TODO files with exact queries; nothing invented |
| Generated docs read as machine prose | Flagged in FINAL_REPORT; first-person sections marked for rewrite |
| Three-beta loop breaks tests that pin old JSON keys | Keep the beta = 1.0 results at the old key paths as well as under `by_beta` |

## Verification (end to end)
1. `.venv/Scripts/python.exe -m pytest` green, tree clean afterwards.
2. `.venv/Scripts/python.exe scripts/run_all.py --full` then the build scripts; `git status` shows no diff on a second run.
3. Item H clone comparison passes.
4. `git log main..final` has no Claude trailers; `git rev-parse main credit-core v0.1 credit-core-1` unchanged from the values recorded at step 0.
