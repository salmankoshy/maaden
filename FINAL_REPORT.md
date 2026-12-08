# Final build report (branch `final`)

Work done by the agent on 2026-11-13 and 2026-11-14, following `docs/FINAL_PLAN.md`. Nothing was pushed, tagged, merged or deleted. `main`, `credit-core`, `v0.1` and `credit-core-1` point where they did at step 0 (65fd24d, f36f72d, 28be33c, 65fd24d). Numbers below come from `results/credit.json`, with key paths in brackets.

## Commits on `final` (after `main`)

| Commit | Item |
|---|---|
| ee9b3b8 | Plan |
| 9af76ac .. aae415d | A: 22 credit-core commits, cherry-picked |
| 5bd5644 | A: main's guidance framing in generated docs |
| 5a69819 | B: tests write to a temp dir; deterministic xlsx |
| 5cb0f31 | C, D, E, rate model, F |
| 57c97ea | G: audit and fixes |
| ddcbc67 | H, I: refreshed figures, this report, CLAUDE.md phase line |
| (this commit) | Owner review: Note 46.1.2 rate comparison, revenue-based Note 46.1.3 pass-through |

The 22 picked commits and the agent's own commits still carry `Co-Authored-By: Claude` trailers. Stripping them was blocked, so you chose to do it with your own rebase (option a).

## What changed vs `credit-core`

1. **Cost pass-through is an axis.** Pass-through is the share of a revenue move that reaches EBITDA; the axis runs 0.5 to 1.0, and credit-core's fixed-cost model is 1.0.
   - Tier 2, Q2-Q13 and the regression sensitivity run at 0.5 / 0.75 / 1.0 on the same draws.
   - Quarterly OLS cannot identify pass-through, which is reported as a finding (decisions 43).
2. **Filing-calibrated case (from the audit).**
   - FS Note 46.1.3 (p.192) over 10% of FY25 segment revenue implies pass-through of 0.92 for aluminium, 1.00 for gold and 0.17 for phosphate (against the model's own price slope: 0.997, 0.999, 0.197).
   - The note does not state its price or volume basis, so this is a labelled case, not the base (decisions 55).
3. **Floating share is 70.4%, not 82.6%.**
   - Note 46.1.2 (p.192) gives fixed-rate borrowings directly; SIDF loans are fixed as well as the sukuk, and no swaps were held.
   - The 100bp shock now costs 228.85 a year instead of 268.7.
   - The company's own +100bp figure is 333.83 (FY24: 480.81). That is more than 1% of all year-end principal (325.29; FY24 362.70), so no year-end balance reproduces it; the note gives no basis. Reported beside the model, not reconciled (decisions 56, `rate_sensitivity_vs_filing`).
4. **Debt currency split from Note 35.11, with the sukuk classified as USD.**
   - Drawn debt is 47.1% USD.
   - Floating debt is 57.8% SAR and 42.2% USD.
5. **Disruption grid informed by four cited events** (`inputs/disruption_events.csv`). A 12-month mean outage was added.
6. **Statistics.**
   - The capex grid now starts at 0.
   - The frontier is reported at the UCB, the point estimate and the LCB.
   - Zero-hit proportions carry a rule-of-three bound over the n/2 antithetic pairs.
   - Multi-level cross-entropy is used when the IS pilot has no hits.
7. **Sourced claims:** PIF stake 63.78% (not 65%), Moody's rating via Argaam, covenants (Note 35.13), the SAMA peg, and swaps (Note 46.1.2).
8. **Reproducibility.**
   - `--out-dir` / `MAADEN_OUT_DIR`, so tests no longer write into `results/`.
   - The Excel model and the slide deck rebuild to identical bytes.
9. **Deliverables.** Generated from the JSON, with key paths:
   - draft report, final report and two-page memo;
   - 10-minute video script;
   - 9-slide deck (`slides/presentation.pptx`);
   - README table and decisions 43-56.
   - Qualitative claims are checked against the numbers when the documents build.
10. **What still matches credit-core at pass-through 1.0.** Results are identical key by key except the Tier 1 rate shock, Q11 and Q12 (floating share) and Q10 (new 12-month case).

## Headline numbers (Tier 2, 10,000 antithetic paths, seed 42; CIs are 95% on pair means)

| | Pass-through 0.50 | 0.75 | 1.00 (costs fixed) | Filing-calibrated (Note 46.1.3) |
|---|---|---|---|---|
| P(max L > 3.0x), zero capex | 0.00% (0.00-0.06%) | 0.29% (0.18-0.40%) | 5.22% (4.80-5.64%) | 0.00% (0.00-0.06%) |
| P(max L > 3.0x), 15.5bn a year (guidance marker) | 46.45% (46.06-46.84%) | 52.70% (52.27-53.13%) | 56.57% (56.06-57.08%) | 42.79% (42.30-43.28%) |
| Frontier at 5%, Tier 2 grid (UCB to LCB) | 8.5-9.0bn | 4.5bn | none at UCB (LCB 0) | 9.5bn |
| Frontier at 10%, Tier 2 grid | 10.0-10.5bn | 6.5bn | 2.0-2.5bn | 10.5-11.0bn |
| Frontier at 5%, Q12 (no policy, Vasicek rates) | 9.2bn | 4.9bn | none | not run |
| Frontier at 10%, Q12 | 10.4bn | 6.7bn | 2.7bn | not run |

Keys:
- Zero-capex and guidance rows: `passthrough.by_beta[b].zero_capex.high` and `passthrough.by_beta[b].headline[2].any_year`.
- Tier 2 frontiers: `passthrough.by_beta[b].frontier.high[lim]`.
- Q12 frontiers: `overnight.q12_optimize[__betaX].frontier[0]`.
- Filing-calibrated column: `passthrough.sensitivity.filing_note_46_1_3.block`.

At pass-through 1.0, two independent 1M-path runs give zero-capex breach of 5.04% (4.99-5.08%) and 5.06%, right at the 5% limit. "Infeasible" there means at the limit, with segment EBITDA unfloored (audit F9, F10).

## Reproducibility (item H)

A fresh clone of `final` at 5cb0f31, a new venv from Python 3.13.2 and the pinned `requirements.txt`, then `pytest` (193 passed) and `run_all.py --full`:
- every overnight JSON, every CSV table and the xlsx are byte-identical to the commit;
- `credit.json` and `results.json` are identical apart from `git_hash`.

Six PNGs differed: `q5_ou_vs_gbm.png` and `q9_deferral.png` at all three pass-through values.
- The difference is a title-text strip.
- The committed versions still read "held flat (assumption)", because they were drawn before the label change. That was a stale artefact, not nondeterminism.
- The clone's versions were taken into this commit.

The clone was then fast-forwarded to 57c97ea and `run_all.py` and `pytest` were run again: 193 passed, and every output was byte-identical except `credit.json` and `results.json`, which differ only in `git_hash`.

## Open decisions (yours)

1. **Filing-calibrated pass-through as base?** Note 46.1.3 gives phosphate about 0.17, outside the 0.5-1.0 axis. Find out what "phosphate prices" and volume the note uses. If it is DAP on sales volume, it is the strongest pass-through evidence you have, and the frontier at 5% is about 9.5bn.
2. **Re-anchor at H1-26?** The interim in `source/` gives 1.38x (audit F2). Your earlier decision was the FY25 audited base.
3. **Capex cases.** Add FY25 actual (6.9bn) and the H1-26 run-rate as named cases, and a Phosphate 3 EBITDA ramp (audit F3).
4. **Liquidity cap.** The RCF matures December 2027 (Note 35.9). Either keep "assumes renewal" or make the cap time-varying (audit F4).
5. **Severance fee:** income-based (base) or fixed charge (sensitivity, decisions 48).
6. **Remaining audit items:** F7, iid tail-quantile CIs in Q2 and the Q13 collar row, which need reruns; F8, point estimates without CIs.

## Checklist (only you can do these)

- [ ] Strip Claude trailers from `main..final` with your rebase, then check `git log main..final | grep -ci "co-authored-by\|claude-session"` is 0.
- [ ] Verify inputs against the PDFs:
  - Note 35.11 p.183, where the sukuk row is labelled "(SAR)" but classified USD.
  - Note 46.1.3 p.192, the phosphate sensitivity basis.
  - Note 46.1.2 p.192, the fixed and variable split.
  - `capex_mine_properties` / `capex_cwip`, which the auditor could not locate.
  - The rows citing image-only pages p.128 and p.131; their values are on p.150-188.
  - `capex_guidance_2026`: 15,500 against "approximately $4.2 billion" (15,750) in the Q1-26 release.
- [ ] Moody's rating: the source is a February 2025 news report. Confirm it with Moody's or a later action.
- [ ] Open `results/maaden_credit_model.xlsx` once in Excel so the formulas calculate; check the Pass-through sheet.
- [ ] Rewrite the prose in your own voice. This covers the sections marked REWRITE in `docs/final_report.md`, the whole draft and final reports, the memo and the video script.
- [ ] Record the 10-minute video from `slides/presentation.pptx` and `docs/video_script.md`.
- [ ] Export every Claude Code and claude.ai transcript to `docs/ai_transcripts/` (missing transcript = half grade).
- [ ] Submit the draft (Nov 20), present (Dec 2), submit the final (Dec 16), and tag when you choose.

## Failures and deviations

- **Trailer stripping:** blocked; deferred to you.
- **FRED SAIBOR:** returned 404; SOFR proxy kept (decisions 46).
- **Plan item C1:** the derived USD share is computed in code, not stored as a row.
- **Q6 2020-22 share:** reported as a count, without a CI.
- **Filing-calibrated case:** Tier 2 only; the overnight items were not rerun at it.
- No item failed three times.

## Dec 7 run

Work done by the agent on 2026-12-07 from the Dec 7 instructions. Nothing was pushed, merged, tagged or deleted, and `docs/ai_transcripts/` was not touched. Numbers come from `results/credit.json`, with key paths in backticks.

### Commits

| Commit | What |
|---|---|
| ab63b66 | Pre-existing uncommitted work: overnight outputs regenerated at 0d52545 (F8 intervals on Q2, Q3, Q5, Q6, Q9, Q10, Q11), and the Dec 1 tables in `build_final_docs.py` |
| 7d050e7 | Pre-existing uncommitted work: `docs/draft_report_submit.md` and `.html` (the submitted draft), `AGENTS.md` (the operating rules for non-Claude agents) |
| 727ad23 | Item 8: pytest and `run_all.py --full`, the Q12 pass at the Note 46.1.3 betas, rebuilt figures, xlsx, docs and deck; README corrections; decision 64; item 9 settled |
| 66691a2 | Phase 2: `docs/final_report.md`, `.html`, `.pdf` |
| 9959ccb | Phase 3: `HOW_TO_RUN.md`, video script and deck updates |
| (this commit) | `HOW_TO_RUN.md` test record, this section |

### Done

- Phase 0. Items 1 to 7 were already committed on Dec 1 (c78304c to 0d52545), so I skipped them: input verification (`docs/input_verification.md`), the Note 46.1.3 basis (decision 58), the Phosphate 3 ramp (59), named capex cases (60), audit F7 and F8 (61), the H1-26 re-anchor (62) and the 100,000-path filing case (63). The Q12 pass at the filing betas was coded in item 7 but had not been run; item 8 ran it.
- Item 8. 212 tests passed. `run_all.py --full` took 17.6 minutes. Every point estimate that existed before reproduces exactly. The only changed values are interval keys (F7: the Q2 covenant-level and CFaR intervals now use the pair bootstrap at 0.5 and 0.75 as well) and the three Q13 collar CRN rows, whose "without" SE now uses two independent iid streams. New keys: `overnight.q12_optimize__filing`, `*_ci` intervals on the 0.5 and 0.75 overnight items, `variance_reduction_factor_ci` on every Q13 row, and `gbm_<limit>_range` on every Q12 frontier row. The xlsx rebuilt byte-identical.
- Item 9. The two 1M-path zero-capex runs at pass-through 1.0 (constant rate) are 5.04% (4.99% to 5.08%), seed 4042, and 5.06% (5.02% to 5.10%), seed 4043 (`overnight.q12_optimize.zero_capex_no_policy_large_sample[0].constant_rate` and `[1]`). The newer notes are right. The older "5.06% and 5.05%" figures are not in `credit.json`. With Vasicek rates the same runs give 5.01% and 5.03% (`[0].vasicek`, `[1].vasicek`).
- Phase 2. `docs/final_report.md` has the 12 sections and appendices A to C, with the approved points in sections 2, 9a, 9b, 10, 11 and appendix C. The draft had no in-class presentation row in its body; the schedule table that contained "Dec 2 in-class presentation" was dropped with the rest of section 7. The PDF is 13 pages, rendered from the Markdown through HTML with headless Edge.
- `scripts/build_final_docs.py` used to overwrite `docs/final_report.md`. It now writes `docs/final_report_generated.md`, the key-cited source for the hand-written report (decision 64).
- Phase 3. README now states 70.4% floating with the 82.6% history, model +100bp SAR 228.85m against the company's SAR 333.83m, and an AI credit line. `HOW_TO_RUN.md` was tested on a fresh clone. The video script is 1,326 spoken words with no colons, semicolons or parentheses in spoken lines, and the deck's last slide adds FY25-actual capex and the filing-case frontier.

### Failed or not done

- No item failed three times.
- The fresh-clone test cloned the local repository, because `final` is not on GitHub. The `git clone ... && git switch final` instructions work only after you push `final`.
- The `markdown` and `pymupdf` packages used to build and check the PDF were installed in a scratch folder, not in `requirements.txt`. Rebuilding the PDF needs those or pandoc.
- I did not rewrite the generated documents (`credit_memo.md`, `draft_report.md`, `final_report_generated.md`) into your voice; they are still marked DRAFT.

### Headline numbers, old and new

"Old" is the submitted draft (`docs/draft_report_submit.md`, Nov 30). Base-case values did not change; the new rows are new cases or intervals.

| Quantity | Old | New | Key |
|---|---|---|---|
| Zero-capex breach, pass-through 1.0 | 5.22% (4.80 to 5.64%) | unchanged | `passthrough.by_beta["1.00"].zero_capex.high` |
| Guidance breach, 0.5 / 0.75 / 1.0 | 46.45% / 52.70% / 56.57% | unchanged | `passthrough.by_beta[b].headline[2].any_year` |
| Q12 5% frontier, 0.5 / 0.75 / 1.0 | 9.2bn / 4.9bn / none | unchanged, now with ranges 9.2 to 9.3 / 4.9 to 5.1 / none (LCB 0.1) | `overnight["q12_optimize__beta0.50"].frontier[0]["gbm_0.05_range"]` and siblings |
| Q12 10% frontier, 0.5 / 0.75 / 1.0 | 10.4bn / 6.7bn / 2.7bn | unchanged, ranges 10.4 to 10.5 / 6.7 to 6.9 / 2.7 to 2.8 | `...frontier[0]["gbm_0.1_range"]` |
| Filing case 5% frontier | 9.5bn (Tier 2 grid, 10,000 paths) | 9.9bn (Q12, 100,000 paths; 9.9 to 10.0) | `overnight.q12_optimize__filing.frontier[0]["gbm_0.05"]` |
| Filing case 10% frontier | 10.5 to 11.0bn (grid) | 11.2bn (Q12) | `overnight.q12_optimize__filing.frontier[0]["gbm_0.1"]` |
| Filing case, 75% collar and 50% deferral, 5% | not run | 12.1bn | `overnight.q12_optimize__filing.frontier[16]["gbm_0.05"]` |
| 1M-path zero-capex runs | 5.04% and 5.06% | 5.04% (4.99 to 5.08) and 5.06% (5.02 to 5.10) | `overnight.q12_optimize.zero_capex_no_policy_large_sample` |
| Antithetic VRF at guidance / zero capex | 3.7 / 1.06 | 3.7 (3.6 to 3.8) / 1.06 (1.04 to 1.07) | `overnight.q13_variance_reduction.rows[2]`, `rows[0]` |
| CRN VRF, 500m capex step | 26.5 | 26.5 (26.1 to 26.9) | `overnight.q13_variance_reduction.rows[7]` |
| CRN VRF, collar rows (F7) | 17.64 / 40.69 / 53.35 | 17.39 / 40.66 / 53.39 | `overnight.q13_variance_reduction.rows[4]`, `[6]`, `[8]` |
| Breach at FY25 actual capex, 0.5 / 0.75 / 1.0 | not in draft | 0.71% / 10.56% / 22.60% | `passthrough.named_capex.by_beta[b].ramp_off.fy25_actual.any_year_high` |
| Ramp on minus off at guidance, 0.5 / 0.75 / 1.0 | not in draft | -11.48 / -6.85 / -4.21 pts | `passthrough.p3_ramp.paired_on_minus_off[b].guidance` |
| H1-26 anchor leverage | 1.38x (text only) | 1.38x | `passthrough.sensitivity.h1_26_reanchor.leverage_at_anchor` |

### Every ASSUMPTION row in `inputs/assumptions.csv`

Rows whose `source` is ASSUMPTION, PLACEHOLDER or "Analyst assumption". The four PLACEHOLDER rows are not read by `src/` or `scripts/` and feed no published number.

| Key | Value | Unit | Label in `source` | Note |
|---|---|---|---|---|
| `breach_threshold_low` | 2.5 | x | Analyst assumption | Phase 2 review: inside company 2-3x target range |
| `breach_threshold_high` | 3.0 | x | Analyst assumption | = top of company target range |
| `covenant_test_freq_months` | 3 | months | Analyst assumption | Default; covenant terms not disclosed |
| `sim_n_paths` | 10000 | paths | Analyst assumption | Even number; antithetic pairs |
| `sim_seed` | 42 |  | Analyst assumption | Rule 4 |
| `sim_n_months` | 12 | months | Analyst assumption | v0.1 horizon |
| `months_per_year` | 12 | months | Analyst assumption | Unit constant (dt = 1/months_per_year) |
| `price_fit_start` | 2010-01-01 | date | Analyst assumption | GBM fit window start; end = price_anchor_date |
| `drift_mode` | zero |  | Analyst assumption | zero / historical |
| `ci_level` | 0.95 |  | Analyst assumption | Normal-approx CI on pair means |
| `percentiles` | 5,25,50,75,95 |  | Analyst assumption | Percentiles of month-12 leverage |
| `zero_hit_bound_k` | 3 |  | Analyst assumption | Rule of three: p < k/n when no breaches |
| `calib_quarters` | Q1-26,Q2-26 |  | Analyst assumption | Basis b and unit cost c anchored on H1-26 |
| `ltm_hist_quarters` | Q3-25,Q4-25,Q1-26,Q2-26 |  | Analyst assumption | Reported quarters feeding the LTM and non-Al LTM |
| `backtest_periods` | Q4-25,Q3-25,FY25,FY24 |  | Analyst assumption | Periods with production volumes for the margin back-test |
| `nd_anchor_period` | 31-Dec-25 |  | Analyst assumption | Balance sheet date for net debt |
| `capex_ladder_base_annual` | 15500 | SAR m | PLACEHOLDER | 2026 guidance held flat. NOT the $110B plan (~SAR 41bn/yr). Machinery test only |
| `pi_expected_inflation` | 0.025 | ratio | PLACEHOLDER | Replace with sourced forecast |
| `cash_floor_c_min` | 5000 | SAR m | PLACEHOLDER |  |
| `repay_share_phi` | 0.5 | ratio | PLACEHOLDER |  |
| `p3_capacity_kmt` | 1500 | kmt | ASSUMPTION | ASSUMPTION. Phosphate 3 Phase 1 added phosphate fertilizer capacity per year. No document in source/ states a capacity (IR p.11, 16, 17, 27, 34 and the ... |
| `p3_ramp_share` | 0,0.25,0.5,0.75,0.9 | share of capacity by model year 2026-2030 | ASSUMPTION | ASSUMPTION. Output as a share of p3_capacity_kmt in each model year 2026-2030. Zero before p3_first_production_year (sourced 2027); slow linear ramp that ... |

Rows labelled ANALYST (119; simulation settings, grids and model switches, each with a note in the csv): `credit_ebitda_multiplier`, `credit_threshold`, `credit_rate_shock_bp`, `credit_first_year`, `credit_last_year`, `credit_capex_search_low`, `credit_capex_search_high`, `credit_capex_search_tol`, `credit_chart_capex_low`, `credit_chart_capex_high`, `credit_chart_capex_step`, `credit_mc_capex_low`, `credit_mc_capex_high`, `credit_mc_capex_step`, `credit_mc_curve_x_low`, `credit_mc_curve_x_high`, `credit_mc_curve_x_step`, `credit_mc_ci_z`, `credit_oa_pilot_n`, `credit_oa_abs_error`, `credit_oa_rel_error`, `credit_oa_compare_capex`, `credit_oa_second_seed`, `credit_oa_replication_n`, `credit_reg_cap_x`, `credit_mc_ebitda_percentiles`, `on_capex_low`, `on_capex_high`, `on_capex_step`, `on_tail_q`, `on_tail_n_boot`, `on_tail_cap_x`, `on_tail_tol`, `on_corp_quarters`, `on_quarters_per_year`, `on_is_pilot_n`, `on_is_n`, `on_is_capex_high`, `on_is_x_alt`, `on_ou_n_boot`, `on_ci_tail`, `on_bt_start`, `on_bt_window_months`, `on_bt_horizon`, `on_bt_n_sims`, `on_bt_low`, `on_bt_high`, `on_bt_stress_fit_end`, `on_bt_stress_end`, `on_bt_recent_start`, `on_collar_floor`, `on_collar_tenor_years`, `on_collar_ratios`, `on_asian_months`, `on_asian_price_n`, `on_asian_strike_n`, `on_policy_capex_step`, `on_defer_triggers`, `on_defer_fractions`, `on_defer_roics`, `on_defer_lag_years`, `on_dis_lambdas`, `on_dis_means`, `on_dis_haircuts`, `on_dis_laws`, `on_dis_max_events`, `on_vas_start_date`, `on_vas_end_date`, `on_vas_start_month`, `on_vas_percent_units`, `on_vas_swap_shares`, `on_vas_swap_tenor`, `on_opt_n_paths`, `on_opt_hedges`, `on_opt_triggers`, `on_opt_fractions`, `on_opt_swaps`, `on_opt_roic`, `on_opt_limit`, `on_opt_limits_sensitivity`, `on_opt_alpha`, `on_opt_delta_pts`, `on_opt_points_per_unit`, `on_opt_subset_n0`, `on_opt_subset_step`, `on_opt_subset_max`, `on_opt_kn_n0_cost`, `on_opt_kn_n0_breach`, `on_opt_tol`, `on_opt_edge_n_paths`, `on_opt_edge_runs`, `on_vr_n_paths`, `on_vr_capex`, `debt_ccy_currency`, `debt_ccy_fixed`, `credit_passthrough_grid`, `credit_passthrough_report`, `credit_passthrough_legacy`, `passthrough_calib_quarters`, `on_curve_capex_points`, `on_tail_figure_capex`, `on_vr_collar_ratio`, `on_is_ce_rho`, `on_is_ce_max_iter`, `commodity_sens_segment_sales`, `p3_margin_basis`, `named_capex_cases`.

### Only you can do these

- [ ] Read `docs/final_report.md` and the PDF, and rewrite any sentence that does not sound like you. Sections 9 and 10 use the points you approved, in my wording.
- [ ] Decide whether `docs/final_report.html` and `.pdf` stay committed or are built at submission time.
- [ ] Push `final` (or merge it to `main`) so the clone instructions in `HOW_TO_RUN.md` and the report work, then tag when you choose.
- [ ] Strip Claude trailers from `main..final` with your rebase.
- [ ] Export every Claude Code and claude.ai transcript, including this session, to `docs/ai_transcripts/`.
- [ ] Confirm the Moody's rating from Moody's or a later action.
- [ ] Open `results/maaden_credit_model.xlsx` once in Excel so formulas calculate.
- [ ] Record the 10-minute video from `slides/presentation.pptx` and `docs/video_script.md`.
- [ ] Decide the open model questions: the liquidity cap after the December 2027 RCF maturity, the severance fee basis, and whether the Phosphate 3 ramp or the H1-26 anchor should become the base.
- [ ] Replace or remove the four PLACEHOLDER rows, and source the Phosphate 3 capacity and ramp.
- [ ] Submit the final report by December 16.

## Review fixes

Work done on 2026-12-07 against `docs/review.md` (findings B1 to B23). Seed 42 throughout; every number below is read from `results/credit.json` after `run_all.py --full` (24 min 19 s, exit 0). Nothing was pushed, merged or tagged, and `docs/ai_transcripts/` was not touched. The base model is unchanged: every base headline key below has the same value as at `b829860`. The new results are cases reported beside the base.

### Status by finding

| ID | Status | What changed, or why not |
|---|---|---|
| B1 | Partly fixed | `final_report.md` Appendix C and `README.md` now say the transcripts are attached to the Gradescope submission and are not in the repository. Exporting and attaching them is an owner action. |
| B2 | Partly fixed | `source/README.md` (now tracked through a `.gitignore` exception) lists every filing with its public link, date and SHA-256; `HOW_TO_RUN.md` points to it instead of the uncommitted PDFs. The `final` branch is still not on `origin`: pushing is an owner action. |
| B3 | Fixed | `credit_mc.calibration_estimates` computes annual-scale volatility and correlation from overlapping 12-month changes, with chi-square and Fisher z intervals on n = 16 non-overlapping years. The annual-scale case is a column in the §6.1 breach and frontier tables and the §6.4 policy frontier table, and the frontier is reported as a range (decision 65). |
| B4 | Fixed | The report says the monthly base understates joint downside risk and ties it to the backtest under-coverage (§1, §6.1, §6.5). Annual-scale volatility alone and correlation alone are separate rows in §6.3. The 2010-start coverage figures and a longer backtest horizon were not added. |
| B5 | Not fixed | Not in the fix list. The DAP Lilliefors rejection is still not stated in the report. |
| B6 | Fixed | Selection reruns at guidance capex (15.5bn) on batch means of antithetic pairs; δ = 1 point, justified as about SAR 0.19bn of capex at β = 0.75 (decision 67). The degenerate zero-capex result is removed from the report and marked superseded in `decisions.md` §39. |
| B7 | Fixed | §6.1 has the fresh-stream and doubled-n validation table. |
| B8 | Not fixed | Not in the fix list. No joint-confidence statement or Bonferroni adjustment was added. |
| B9 | Fixed | §9(c) rewritten: ESS and mean-weight diagnostics (`importance.diagnose`, decision 68), where and why IS failed, the withdrawn "multi-level" claim, and the crude rule-of-three estimate the report relies on. §5 VRF range corrected to 3.7 to 5.6. |
| B10 | Fixed | Q10 adds `history_rows` at 0.0667 a year (3 events in 45 years, decision 69). The 0.5-a-year row is labelled a stress scenario in §6.4 and on slide 7. |
| B11 | Partly fixed | The 2026 spot-start case is in §1, §6.3 (table and a paragraph saying it cuts against the headline) and the video. The fit-window and severance sensitivities and the tornado table were not added. |
| B12 | Partly fixed | Funding-gap probabilities at every named capex are in `credit.json` and §6.2. The waterfall still refinances without a liquidity cap. |
| B13 | Partly fixed | New-capex EBITDA at 10% ROIC with a 2-year lag (`capex_return`, decision 66) is a §6.3 row, in the summary and in the video. The base still adds no EBITDA from capex. |
| B14 | Not fixed | Not in the fix list. The β = 1.0 "none" is still not qualified with the pooled 1M estimate or an EBITDA-floor case. |
| B15 | Not fixed | Not in the fix list. |
| B16 | Fixed | §12 and Appendix A cite slide-level lectures: variance reduction to IEOR 221 Module 10 pp. 9 to 11, SAA to Lecture 16 slide 22 and Lecture 17 slides 16 to 18, plus the L10 to L15 rows. The same table is in `final_report_generated.md`. |
| B17 | Fixed | `decisions.md` §18 (3/(n/2)), §39 (5.04% and 5.06%) and the nominal-versus-real ADF entry are corrected. |
| B18 | Fixed | The three backspace characters and the stray `|` are gone; `scripts/build_report_pdf.py` rebuilds the HTML and PDF and refuses a 0x08 character. β renders in the PDF (checked on page 4). |
| B19 | Fixed | `HOW_TO_RUN.md` notes `py -3.13` and the four-minute test time. |
| B20 | Not fixed | Not in the fix list. The 2.5x threshold and the threshold sweep are still not reported. |
| B21 | Not fixed | Not in the fix list. |
| B22 | Not fixed | Not in the fix list. |
| B23 | Fixed | Video script: a ± interval on the headline, the antithetic line corrected, selection at guidance with the δ sentence, 100,000 paths for the frontier, outages history-first, calibration and spot start under model risk. 1,000 to 1,500 spoken words, 10:00, no colons, semicolons or brackets (`test_final_docs`). |

The report also fixes §6.5: the OU figure the report relies on is the Kendall-corrected 0.93%, with the raw-fit 0.32% beside it, and the sign flip at guidance is attributed to the raw fit.

### Old versus new headline numbers

| Quantity | Before (`b829860`) | After | Key |
|---|---|---|---|
| Zero-capex breach, β = 0.50 / 0.75 / 1.00 | 0.00% / 0.29% / 5.22% | unchanged | `passthrough.by_beta["…"].zero_capex.high.p` |
| Guidance breach, β = 0.75 | 52.70% | unchanged | `passthrough.by_beta["0.75"].headline[2].any_year.p` |
| 5% frontier, monthly, β = 0.50 / 0.75 / 1.00 / Note 46.1.3 | 9.2 / 4.9 / none / 9.9bn | unchanged | `overnight["q12_optimize__beta…"].frontier[0]["gbm_0.05"]`, `overnight.q12_optimize__filing.frontier[0]["gbm_0.05"]` |
| 5% frontier, annual-scale, β = 0.50 / 0.75 / 1.00 | not computed | 6.8 / 0.9 / none | `overnight["q12_optimize__annual_beta…"].frontier[0]["gbm_0.05"]` |
| 5% frontier reported, β = 0.50 / 0.75 | single value | 6.8 to 9.2 / 0.9 to 4.9bn | the two rows above |
| Al-DAP correlation, monthly / annual-scale | 0.09 / not computed | 0.09 (-0.05 to 0.22) / 0.67 (0.26 to 0.88), n = 16 | `passthrough.sensitivity.calibration.estimates` |
| Guidance breach, 2026 spot start, β = 0.75 | not reported | 25.09% (24.40 to 25.78%) | `passthrough.sensitivity.start_prices_2026.named_capex["0.75"].guidance.any_year_high` |
| Guidance breach, 10% ROIC on capex, β = 0.75 | not computed | 35.73% (35.10 to 36.36%) | `passthrough.sensitivity.capex_return.named_capex["0.75"].guidance.any_year_high` |
| Outage effect at 16bn, β = 0.50 / 0.75 / 1.00 | +41.24 / +32.84 / +25.99 pts (unlabelled) | history rate +10.28 / +7.34 / +5.23 pts; stress unchanged | `overnight["q10_disruption__beta…"].history_rows[92].diff`, `.rows[560].diff` |
| Selection | KN keeps three collar configs at zero capex (degenerate) | at guidance, subset keeps 75% collar + 50% deferral ± swap; vs no policy -10.83 pts (-11.03 to -10.62) at 0.75 | `overnight["q12_optimize__beta0.75"].selection_guidance` |
| IS VRF reported in §5, β = 1.0 | 3.7 to 7.5 | 3.7 to 5.6 at 3.0x; β = 0.5 flagged unreliable (ESS 11) | `overnight.q4_importance.rows_x3[i].variance_reduction_factor`, `overnight["q4_importance__beta0.50"].rows_x3[0].is` |
| OU zero-capex breach, β = 1.0, as reported | 0.32% (raw fit) | 0.93% (0.74 to 1.12%) corrected, 0.32% raw beside it | `overnight.q5_ou.rows[0].p_ou_c`, `.p_ou_hat` |
| SAA validation, β = 0.75 | not reported | fresh stream 4.86% (4.73 to 4.98%); s* at 2n 4.94bn | `overnight["q12_optimize__beta0.75"].frontier[0].validation` |

### Verification

- `pytest`: 224 passed (2 min 44 s) in the working tree.
- `run_all.py --full`: exit 0, 24 min 19 s.
- Report PDF rebuilt with `scripts/build_report_pdf.py` (headless Edge, MathJax); 18 pages, no 0x08 character, β renders.
- Fresh clone of `final` at `f23f3d0` into a temp folder, new `py -3.13` venv, `pip install -r requirements.txt`: 224 tests passed (3 min 3 s), `run_all.py` and the five document builders exited 0, and the only differences from the committed files are the git-hash stamps in `README.md`, `results/credit.json` and `results/results.json`.

## Review fixes, round 2

Same rules as above. `docs/review.md` is now untracked and listed in `.gitignore`. It stays on disk as review notes and is not a deliverable; the finding IDs below refer to it.

| ID | Status | What changed |
|---|---|---|
| B14 | Fixed | Every place the β = 1.0 "none" frontier appears now says it is a knife-edge. The two 1M runs pool to 5.05% (5.02 to 5.08%), 0.05 points over the limit (`joint_confidence.zero_capex_beta_1_pooled_1m`), and with segment EBITDA floored at zero the 5% grid frontier is 0.5bn (`passthrough.sensitivity.segment_ebitda_floor`). This covers the summary, §6.1, §6.3 and §7 of the report, the generated report, the credit memo, the video, slides 5 and 9, the interview Q&A and the README (decisions 70, 71). |
| B8 | Fixed | New §6.6 and `src/joint_ci.py` (decision 70). The frontier search needs no correction because breach is pathwise monotone in capex, so a wrong frontier needs the single interval at the boundary to miss; two tests check this. The §6.4 policy table (15 paired differences) gets Bonferroni intervals at z = 2.94; only the collar at β = 0.75 changes verdict, and its interval now includes zero. The §6.2 named-capex levels (12) get z = 2.87, with a widest joint half-width of about 1 point. |
| B5 | Fixed | §4 states that Lilliefors rejects normal DAP returns (p = 0.001, excess kurtosis 4.9), and §6.5 links it to the under-coverage. |
| B11 | Fixed | §6.3 adds the fit-window-from-2000, severance-as-fixed-charge and floored-EBITDA rows, plus a table ranking 13 input changes by how far they move the β = 0.75 5% frontier. |
| B15 | Fixed | §5 says the grid uses 10,000 paths against the pilot's 12,576, with a realized half-width of 0.51 points. |
| B20 | Fixed | §6.3 has a threshold sweep from 1.5x to 4.0x (`passthrough.sensitivity.threshold_sweep`), including the 2.5x second threshold. |
| B21 | Partly fixed | The Asian collar now has a result in §6.4: -0.13 points (-0.24 to -0.02), 0.24 points less protection than the standard collar. Nothing was cut. |
| B22 | Fixed | §8 names PCG64 through `default_rng`, the antithetic construction and the `default_rng([seed, k])` stream separation. |

Left as they are:

| ID | Finding | Why it is left |
|---|---|---|
| B12 | The waterfall refinances any shortfall without a liquidity cap; funding gaps exceed committed liquidity on 37% to 47% of guidance-capex paths. | A cap needs a modeling decision on what happens when liquidity runs out: forced capex cuts, equity or state support, or default. That is an owner decision and well over 30 minutes. The funding-gap probabilities are reported in §6.2. |
| B13 | Capex adds debt but no EBITDA in the base. | The 10% ROIC case is reported beside the base. Making it the base means choosing an unsourced return as the central case, which is the owner's call. |
| B21 (the rest) | The Vasicek swap, the Excel workbook and the 18-configuration search add length without decision content. | Cutting sections is an authorial choice. The swap and selection results now carry a sentence of meaning each, and the workbook is the auditable deterministic core. |
| B1, B2 | Transcripts and the pushed branch. | Owner actions: attach the transcripts to Gradescope and push `final`. |
| B4 (the rest) | 2010-start backtest coverage and a longer backtest horizon. | Not requested in either fix list. A 36-month backtest needs a new overnight run. |

`source/README.md` now gives Ma'aden's investor-relations link for the H1 2026 interim financial statements (`fr-maaden-q2-2026-en.pdf`), and the IR page and Q2 2026 earnings presentation beside the Argaam link for the Q2 release. The downloaded file has not been hashed against the recorded SHA-256 yet.

## Review fixes, round 3 (external read)

Verified on 2026-12-07: `pytest` 236 passed; `run_all.py` regenerated results/credit.json; PDF rebuilt at 22 pages (was 21; the extra page comes from table captions and the new text).

| Item | Status | Where / note |
|---|---|---|
| A1 pilot 12,576 vs 10,000 paths; realized half-width | Done | Section 5 sample-size bullet: the pilot asked for 12,576 (range 8,776 to 19,528), the grid runs 10,000. Accuracy at guidance capex: 56.57% +/- 0.51 points (beta 1.0) and 52.70% +/- 0.43 (0.75), "with approximately 95% confidence". |
| A2 Note 46.1.3 42.79% vs 42.11% | Done | Cause: no model difference. The 100k check shares seed 42, so its first 5,000 pairs are the grid sample (nested, not independent). `credit_passthrough.nested_check` compares the first block with the other 45,000 pairs: filing +0.76 points (+0.23 to +1.28), z 2.84; report betas agree within z of 0.5 (`passthrough.grid_vs_100k`). Q12 frontier runs differ for a separate reason (own stream, Vasicek rates, bisection). Section 6.1 paragraph "Grid runs and frontier runs"; decision 72; tests/test_round3.py. |
| A3 SAA fresh-stream UCB 5.05% | Done | Stated in the SAA validation with the implication: the Note 46.1.3 frontier sits on the limit, so a new stream can put its bound just above 5%; read it as "at about the limit", not safely inside it. |
| A4 selection ranks on breach only | Done | Section 6.4: hedges close to free under zero drift, so cost is not ranked. |
| A5 "bounded half hour" sentence | Done | Deleted. |
| A6 section 8 packages | Done | Vectorized waterfall, SciPy quantiles and brentq for the collar strike, own bisection, statsmodels HAC/ADF/Lilliefors. |
| A7 macOS and Linux commands | Done | Appendix B and HOW_TO_RUN.md (clone, venv, pytest, run_all, --full, builders, PDF rebuild). |
| B1 section 9(c) vs submitted draft | Done | 9(c) now quotes the draft's claim (SE cut 4.5x at 0.75, 2.4x at 1.0): 1.0 holds (2.37x); 0.75 has ESS 287 and is not relied on. Zero-capex selection story moved from 6.4 to section 9 as one sentence. |
| B2 passive voice | Done | Both sentences reworded. |
| B3 section 12 rows | Partly | Added GBM physical basis (L11 s24) and outage input modeling without data (L12 s14, 17). Regression sensitivity (L13 s18) not added: the report does not run a regression sensitivity. |
| C captions, page breaks, Poisson interval | Done | Tables 1 to 11 and Figure 1 numbered and captioned. Tables may now split across pages with the header row repeating; the lowest-filled page is 67% (page 8, before Figure 1, which is kept whole). Outage rate 0.067 a year (0.014 to 0.195, Garwood exact) in sections 4 and 6.4, `outage_rate_history` in credit.json. |
