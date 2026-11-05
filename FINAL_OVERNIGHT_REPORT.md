# Final overnight report (Q1-Q16)

Branch `credit-core`. Nothing pushed or tagged. 175 tests pass (`pytest`, about 55 s). `python scripts/run_all.py --full` recomputes every overnight item in about 3.5 minutes; `run_all.py` never fetches.

Conventions: P(breach) = P(max over 2026-2030 of net debt / EBITDA > 3.0x). Capex is a flat annual amount; results are stored across a capex grid (0 to 22bn), and a single capex point quoted below is a grid point, not a forecast. CIs are 95% from antithetic pair means unless stated. All numbers below are read from `results/credit.json` (`overnight.<item>`); the generated docs cite exact key paths.

Several items share a commit (Q7+Q8, Q9+Q10, Q11+Q12) because they share code and were verified together. The Status checklist in `docs/OVERNIGHT_QUEUE.md` is ticked for Q1-Q15.

## Summary of what matters

1. **With no policy, the 5% limit cannot be met even at zero capex.** Under the plan section 4 rule (s* = max capex with UCB95 <= p_max), the committed 1M-path runs give 5.04% [4.99, 5.08] and 5.06% [5.02, 5.10] at a constant rate. Two earlier diagnostic 1M-path runs (not committed) gave 5.06% and 5.05%, and Q4 importance sampling gives 5.08% [5.04, 5.12]. Under Vasicek rates the committed runs give 5.00% [4.96, 5.04] and 5.02% [4.98, 5.07]. The frontier is infeasible in all of these.
2. **DAP drives this.** At zero capex, breach is 4.97% with all three commodities volatile, 0.00% with DAP sigma set to zero, 1.09% with aluminium sigma zero and 2.92% with gold sigma zero. With costs fixed, a DAP price fall passes in full to EBITDA. This is a model-risk caveat, logged in decisions section 39.
3. **Policies buy little.** At the 5% limit, a 75% collar gives s* = SAR 494m; adding deferral or swaps moves s* by at most about 20m. At 10%, s* ranges from 2,664m (no hedge, 50% swap) to 3,223m (75% collar + 50% deferral above 2.0x). Guidance capex (15.5bn) is far beyond both.
4. **Model risk is as large as any policy.** Under OU, zero-capex breach is 0.32% [0.21, 0.43] against 5.22% under GBM at 10k paths.

## Q1 Housekeeping. Commit 54b4ac0

- Built: CLAUDE.md phase note, `.claude/` in `.gitignore`, results committed, and storage of overnight results in `results/overnight/*.json`, merged into `credit.json` under `overnight`.
- Funding cap is cumulative, as you confirmed.
- Nothing to decide.

## Q2 Tail metrics. Commit 1e8569a. 10 tests (`tests/test_tail.py`)

- Headline: the 95th percentile of peak leverage is 3.25x [2.79, 3.92] at zero capex and 52.7x at 16bn.
- Capped ES (cap 20x) of L_2030 at zero capex is 11.77 [10.67, 12.87]. Uncapped ES is infinite at every capex, because 2.08% of paths have E_2030 <= 0.
- Reverse stress, flat haircut: 62.7% at zero capex (MC; the closed form agrees at 0.627) and 4.9% at 16bn.
- Approximations: order-statistic VaR/ES with a CI from a normal approximation; the leverage cap is a reporting choice. An earlier closed form assumed positive tax; it was fixed with branch logic.
- Decide: whether the report uses capped ES or the infinite-ES statement.

## Q3 Corporate gap resampling. Commit 0152b25. 4 tests

- Headline: resampling the corporate gap instead of fixing it adds +0.23 pts [+0.02, +0.44] to breach at guidance capex. The resampled mean is 1,489 against the fixed 1,440 SAR m.
- Approximations: only 5 quarterly observations (Q2-25 to Q2-26), with iid resampling.
- Decide: keep the gap fixed (it is simpler and the effect is small) or resample.

## Q4 Importance sampling. Commit 8faa3c1. 5 tests

- Headline: at zero capex, IS gives 5.08% [5.04, 5.12] against crude 5.09% [4.99, 5.18] at n = 200,000. The SE ratio is 2.37 (VRF 5.6); at x = 5 it is 2.74.
- Approximations: a one-step cross-entropy mean shift; weights are checked (mean weight about 1).
- Nothing to decide.

## Q5 OU on real prices. Commit a32ad60. 10 tests

- Built: FRED CPI, SOFR and DFF snapshots plus `scripts/fetch_fred.py` (retrieved 2026-11-04); AR(1) with the Kendall correction; ADF test; bootstrap half-life CI (seed 42); exact OU step; GBM vs OU breach curves on CRN.
- Headline at zero capex: GBM 5.22% [4.80, 5.64], OU raw phi 0.32% [0.21, 0.43], OU Kendall 0.93% [0.74, 1.12]. The paired difference (OU raw vs GBM) is -4.90 pts [-5.31, -4.49]. The curves cross at high capex.
- ADF p-values on real prices: aluminium 0.006, DAP 0.07, gold 0.94. Kendall half-life (bootstrap) is aluminium 17.6 months [6.2, 170], DAP 22 [6.4, inf], gold inf.
- Approximations and assumptions:
  - CPI for 2025-10 is missing at source and was log-interpolated (logged).
  - The real series ends 2026-09.
  - No re-inflation, because `pi_expected_inflation` is a PLACEHOLDER.
  - Gold falls back to GBM because its phi is >= 1.
  - DAP's fitted theta is below the FY25 average, so part of the OU effect is a level effect.
- Decide: which price model is the base case. The report currently shows both.

## Q6 Rolling-origin backtest. Commit 6c85630. 6 tests

- Coverage of 12-month P5-P95 bands, target 90%, Newey-West CI:

  | Commodity | GBM | OU Kendall |
  |---|---|---|
  | Aluminium | 83.2% [72.4, 94.0] | 80.9% [70.0, 91.8] |
  | DAP | 77.0% [64.7, 89.4] | 75.4% [62.9, 87.9] |
  | Gold | 68.0% [55.2, 80.7] | 75.7% [64.4, 87.0] |

- 2020-22 with the fit ending 2019-12: the share of months inside the band is aluminium 53% (GBM) / 56% (OU), DAP 17% / 19%, and gold 64% / 72%.
- Approximations: OU is scored with CPI not known at the origin date, which slightly favours it; the 2,000 draws are reused across origins; windows overlap.
- Conclusion: bands are too narrow, most of all in stress. The breach probabilities are probably understated.

## Q7 European collar. Commit 1c0d035. 9 tests in `tests/test_options.py`

- Tests: premiums equal within 1e-8, put-call parity, Black-76 vs risk-neutral MC within 3 SE, ratio 0 equals no hedge exactly, expected P&L zero under zero-drift P, legs match the analytic expectation.
- Strikes at October 2026 spot 3,061: put 2,755, call 3,436.65 (1.1227 x F), premium 66.46 USD/t each.
- Breach change with a 75% hedge: -0.37 pts [-0.57, -0.17] at guidance capex and -0.72 pts [-0.89, -0.55] at zero capex.
- Expected legs per year (75%): upside given up 175.7 SAR m against about 172.5 floor gain. The analytic leg at full production is 225.9.
- Unverified: expected net P&L at 75% is -3.27 SAR m/yr (SE 1.15), 2.8 SE from its analytic value of zero. A unit test at 20k paths passes within 3 SE. I read this as MC noise but have not proven it.
- Assumptions:
  - Spot stands in for F, and historical sigma for implied volatility (no data for either).
  - r = SAR all-in rate; this does not affect the strike ratio.
  - Strikes roll annually at the previous model-year price.
  - Settlement on the annual price; P&L enters EBITDA (hedge accounting).
  - No fees or margin.
- Decide: whether a lender covenant would count hedge P&L in EBITDA.

## Q8 Asian collar. Commit 1c0d035. 7 tests

- Tests: geometric closed form vs MC within 3 SE, CV cuts SE more than 5 times, bounds hold, zero-cost on frozen draws, bridge moments.
- Headline: Asian zero-cost call 3,428.5 (1.1200 x F). The CV SE ratio is about 24 (VRF about 580).
- Versus the European collar at 16bn and a 75% hedge, breach is +0.12 pts [-0.08, +0.32]: not significantly different.
- Approximation: on fresh draws, premiums differ by 0.033 USD/t (SE 0.009), about 0.2% of the premium, because the strike was solved on frozen draws. Monthly prices come from a Brownian bridge inside each annual step.
- A fix during this item: the CV beta was NaN when no path was in the money. It is now guarded and covered by a test.

## Q9 Capex deferral. Commit 4d8165c. 8 tests in `tests/test_policy_sim.py`

- Tests: f = 0 is exactly no policy, ROIC 0 has no EBITDA cost, hand-computed paths, capex conservation.
- Headline at 16bn, 50% deferral above 2.0x, ROIC 10%:
  - Breach change: -5.27 pts [-5.75, -4.79].
  - EBITDA forgone: 162.8 [160.7, 165.0] SAR m/yr.
  - Mean backlog unspent at 2030: SAR 12,650m.
  - All 36 configs are reported across the grid.
- Assumptions: the decision uses last year's leverage; catch-up is capped at the same annual amount; ROIC is an analyst grid; deferral savings are not credited and backlog is not charged.
- Decide: an ROIC range you can defend, and whether 2030 backlog should count as a debt-equivalent.

## Q10 Disruption. Commit 4d8165c. 11 tests

- Tests: lambda = 0 reproduces base exactly; event count within 3 SE of lambda T; duration means and variances; hand allocation cases.
- Headline at 16bn: severe outages (0.5 a year, 6-month mean, 50% haircut) add +18.83 pts [+18.14, +19.52] with exponential durations and +20.44 pts [+19.74, +21.14] with triangular ones.
- Simulated event counts: 0.500, 1.256 and 2.513 against lambda T of 0.5, 1.25 and 2.5.
- Assumptions: revenue is lost with costs fixed (the severe end); aluminium and DAP outages are independent of each other and of prices; overlapping outages are capped at 12 months a year.
- **Historical event citations TODO (Salman).** The grid is a scenario grid, not calibrated.

## Q11 Floating rate. Commit a435aac. 13 tests in `tests/test_rates.py`

- Tests: sigma = 0 path is deterministic; long-run variance within 4 SE; ZCB closed form vs MC within 3 SE; par swap identity; swap at 0% equals floating exactly; no rate risk reproduces the base.
- Fit: SOFR 2018-04 to 2026-10 (more than 5 years; DFF fitted as a comparison only). phi = 0.995, half-life 11.2 years, theta 6.8%. Theta is poorly identified and is an extrapolation.
- 5-year par swap: 4.28%.
- Headline at 16bn: stochastic vs constant rate +0.02 pts [-0.14, +0.18]; a 50% swap changes breach by +0.07 pts [-0.04, +0.18]. At zero capex a 50% swap costs about 20.6 SAR m/yr [19.2, 22.0], because the curve slopes up while the balance shrinks.
- 0.15% of paths go below zero; there is no floor.
- **Flag: debt is mostly SAR (SAIBOR); SOFR is a proxy.**
- Decide: whether to source SAIBOR, and whether existing swaps (NOT_FILLED) change the floating share.

## Q12 Policy optimization and frontier. Commit a435aac. 13 tests in `tests/test_optimize.py`

- Tests:
  - KN constant eta matches a hand value.
  - KN keeps two identical configs at early reps and picks about 50/50 when the means are identical.
  - Correct-selection rate is >= 95% under slippage.
  - Subset selection contains the best config >= 95% of the time.
  - The frontier is monotone in policy strength.
  - The UCB frontier is <= the point-estimate frontier.
- Setup: 18 configs (hedge {0, 50, 75%} x deferral {none, 30% above 2.25x, 50% above 2.0x} x swap {0, 50%}) on 100,000 common paths with GBM prices and Vasicek rates.
- Rule (your decision): s* = max capex with UCB95[p_hat] <= p_max. Each s* is validated on a fresh seed stream and at 2n.
- Frontier (SAR m a year):

  | Config | GBM 5% | GBM 10% | OU 5% | OU 10% |
  |---|---|---|---|---|
  | No policy | infeasible | 2,686 | 5,586 | 7,326 |
  | 50% collar | 322 | 2,943 | 5,779 | 7,477 |
  | 75% collar | 494 | 3,072 | 5,844 | 7,520 |
  | 75% collar + defer 50% above 2.0x | 494 | 3,223 | 6,273 | 8,121 |

- Validation: on fresh streams, p at s* is 4.79% to 4.82% with UCB 4.92% to 4.95%. s* at 2n is within about 45m of s* at n.
- Selection: at the 5% limit, only zero capex has feasible configs (12 of 18). KN and subset selection end in ties within the 1-point delta. KN "picks" hedge 75% because hedging costs nothing under zero-drift P with no fees, not because it is optimal. The largest expected cost of any config is 2.1% of FY25 EBITDA a year.
- Approximations:
  - KN and subset formulas are the standard Kim-Nelson (2001) versions; L15 is not in the repo.
  - Repeated looks in subset selection leave alpha nominal.
  - "delta = 1 pt" on cost is my interpretation: 1% of FY25 EBITDA a year.
  - Monotonicity in capex is assumed for bisection, which deferral can break.
  - ROIC is fixed at 10%.
- An earlier point-estimate rule gave 21 to 64m with no policy. That result was seed-dependent and is superseded.
- Decide: the cost delta interpretation; whether to add a hedge fee so hedges can be ranked; which limit (5% or 10%) the report treats as primary.

## Q13 Variance-reduction table. Commit db77a44. 6 tests

- Tests: VRF identity, independent-difference SE, antithetic zero variance for linear f, antithetic helps for monotone f, CRN zero SE for identical systems.
- VRF at equal n:

  | Technique | Estimand | VRF |
  |---|---|---|
  | Antithetic | zero capex | 1.06 |
  | Antithetic | guidance capex | 3.7 |
  | CRN | 500m capex step | 15 to 26 |
  | CRN | collar vs none | 18 to 53 |
  | Control variate | Asian put | 583 |
  | Importance sampling | zero capex, x = 3 | 5.6 |
  | Importance sampling | zero capex, x = 5 | 7.5 |

- Approximation: the "without" SE in the CRN-collar row treats antithetic flags as iid (labelled in the row).

## Q14 Excel sheets. Commit ba09cd4. 2 new tests (8 in `tests/test_credit_xlsx.py`)

- Built: Policies (Q7, Q9, Q11) and Frontier (Q12, large-sample edge, volatility attribution) sheets. They hold values only and are labelled "not live".
- A test checks that the formula sheets are cell-for-cell identical to a build without the new sheets, and that values match the JSON.
- Unverified: formulas are still not recalculated by a spreadsheet engine (no LibreOffice); a Python evaluator test covers them.

## Q15 Docs. Commit 83e3401. Tests updated in `tests/test_credit.py`

- Built:
  - `docs/draft_report.md`, generated with five course sections, marked DRAFT. Every number carries its credit.json key path, and a test resolves all of them (at least 60).
  - `docs/slides_outline.md`: 8 slides, one claim and one figure each.
  - `docs/interview_qa.md`: 31 questions; Q2-Q12 added.
  - All 19 original `decisions.md` headings filled. Headings 11 (capex ladders) and 14 (natural hedge) state "not built" and name the missing inputs.
  - README "What's built" table, generated.
- Decide: rewrite the prose in your own voice. Confirm decision 13: the severance fee is included in tau_eff, which makes it about 6 times the ex-severance rate.

## Q16 This report. No tag created, as instructed.

## Unverified across items

- Course-slide formulas (IEOR 221 M4/M5/M8/M9/M10, INDENG 174 L12-L15) are not in the repo, so standard references were used. `docs/proposal.md` is empty.
- Q7 expected P&L is 2.8 SE from zero (see Q7).
- The Excel formulas have not been recalculated by an engine.

## What you must do or decide

1. Export AI transcripts to `docs/ai_transcripts/` the same day (CLAUDE.md rule 8; a missing transcript costs half the grade).
2. Tag the phase yourself after review; I did not tag.
3. Base price model: GBM, OU, or both.
4. Primary breach limit: 5% (infeasible with no policy) or 10%.
5. Supply the inputs still NOT_FILLED:
   - Covenants, existing swaps, ratings, PIF stake.
   - H1-26 balance sheet.
   - Project capex schedule.
   - Cost linkage to input prices (the biggest model-risk lever).
   - SAIBOR history.
   - Disruption event citations.
6. Confirm the interpretations: cost delta = 1% of FY25 EBITDA; hedge P&L counts in EBITDA; severance fee treated as part of tax.
