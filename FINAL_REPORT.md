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
