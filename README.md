# Ma'aden capex financing stress test

Credit model for Ma'aden. Course project, INDENG 174. Plan: [maaden-build-plan.md](maaden-build-plan.md).

## What's built

Capex is a constant annual amount over 2026-2030 in every item; results are reported across a capex grid, and 2026 guidance is a marker, not a forecast. Cost pass-through (the share of a revenue change that reaches EBITDA) is an axis: results are shown at 0.5, 0.75 and 1.0, where 1.0 means costs are fixed (a stress). Overnight items (Q2-Q13) are recomputed by `python scripts/run_all.py --full` at those three values; results are under `overnight` in `results/credit.json` (pass-through 1.0 at the plain key, others with a `__beta0.50` / `__beta0.75` suffix).

| Item | What | Code | Status |
|---|---|---|---|
| Tier 1 | Deterministic waterfall, breakevens, funding gap, Excel | `src/credit.py, src/credit_xlsx.py` | built |
| Tier 2 | Correlated GBM, antithetic + CRN, breach vs capex | `src/credit_mc.py` | built |
| Tier 3 | Diagnostics, output analysis, regression sensitivity | `src/credit_analysis.py` | built |
| Q1 | Housekeeping: phase note, .gitignore, results committed | `CLAUDE.md, .gitignore` | done |
| Q2 | Tail metrics, reverse stress | `src/tail.py` | built |
| Q3 | Corporate gap resampling | `src/corporate.py` | built |
| Q4 | Importance sampling | `src/importance.py` | built |
| Q5 | OU on real prices; zero-capex breach GBM 5.2% vs OU 0.3% | `src/ou.py` | built |
| Q6 | Rolling-origin backtest, 2020-22 window | `src/backtest.py` | built |
| Q7 | Black-76 zero-cost aluminium collar | `src/options.py, src/collar.py` | built |
| Q8 | Asian collar, geometric control variate | `src/options.py` | built |
| Q9 | Capex deferral policy grid | `src/policy_sim.py` | built |
| Q10 | Compound Poisson export outages; grid informed by cited events | `src/disruption.py, inputs/disruption_events.csv` | built |
| Q11 | Vasicek (SOFR proxy) and pay-fixed swap | `src/rates.py` | built |
| Q12 | KN + subset selection; frontier at 5%: no policy infeasible (a knife-edge: zero-capex p 5.05% (5.02 to 5.08%) pooled over 2M paths; 0.5bn with segment EBITDA floored at zero), 75% collar SAR 473m | `src/optimize.py` | built |
| Q13 | Variance-reduction summary at equal n | `src/vr_summary.py` | built |
| Q14 | Excel Policies and Frontier value sheets | `src/credit_xlsx.py` | built |
| Q15 | Draft report, slides outline, interview Q&A, decisions | `scripts/build_*.py, docs/` | draft |
| Pass-through | Cost pass-through axis 0.5-1; zero-capex breach 0.00% / 0.29% / 5.22% at 0.50, 0.75, 1.00; regression finding | `src/passthrough.py, src/credit_passthrough.py` | built |
| Debt | Currency split (Note 35.11), floating share from Note 46.1.2 | `src/credit.py` | built |
| Final | Final report, credit memo, video script, slides | `scripts/build_final_docs.py, scripts/build_slides.py` | draft; prose to be rewritten by the owner |

## Credit core (deterministic, FY25 audited base)

How much capex can Ma'aden carry before leverage crosses its own ceiling? Base: audited balance sheet at 31-Dec-25, FY25 group EBITDA of SAR 16,159m. SAR m unless stated.

| Metric | Value |
|---|---|
| Net debt, leases excluded (company definition) | 21,626.45 |
| Net debt / EBITDA | 1.338x |
| Net debt / EBITDA incl. leases | 1.426x |
| EBITDA fall to reach 2.5x / 3.0x | 46.5% / 55.4% |
| Interest cover, on borrowings interest / on total finance cost | 8.76x / 7.44x |
| Liquidity (cash + time deposits + undrawn facilities) | 25,252.97 |
| Floating share of principal | 70.4% |

**Breakeven capex.** Constant annual capex over 2026-2030 at which end-2030 net debt / EBITDA crosses the threshold (SAR m per year). 2026 guidance is 15,500; holding it flat is an assumption.

| EBITDA scenario | Breakeven at 2.5x | Breakeven at 3.0x | First breach year at 3.0x | 3.0x with +100 bp on floating share |
|---|---|---|---|---|
| FY25 EBITDA flat | 15,639 | 17,113 | 2030 | 16,861 |
| x0.9 | 13,528 | 14,855 | 2030 | 14,613 |
| x0.8 | 11,416 | 12,596 | 2030 | 12,365 |

2026 capex guidance (SAR 15,500m) sits about 10% below the 3.0x breakeven of SAR 17,113m.

**Rate sensitivity.** 70.4% of principal is floating (FS Note 46.1.2 gives fixed-rate borrowings, the sukuk and SIDF loans, directly; an earlier derived figure of 82.6% treated SIDF as floating and is superseded, decisions 53). +100 bp on the floating share costs SAR 228.85m a year on today's principal and lowers the flat-EBITDA 3.0x breakeven from 17,113 to 16,861. Applied to all debt it would be 16,755. The company's own +100 bp figure (FS Note 46.1.2) is SAR 333.83m, 1.46% of year-end variable borrowings and more than 1% of all principal (325.29); its basis is not stated, so the gap is reported, not reconciled (FY24 shows the same pattern).

**Maturity wall.** 23.4% of principal falls due in 2030.

| Year | Principal | Share |
|---|---|---|
| 2026 | 2,807.08 | 8.6% |
| 2027 | 2,631.61 | 8.1% |
| 2028 | 3,147.43 | 9.7% |
| 2029 | 4,323.25 | 13.3% |
| 2030 | 7,622.71 | 23.4% |
| 2031+ | 11,996.75 | 36.9% |

![End-2030 leverage against capex](results/figures/credit_breakeven.png)

Excel version: [results/maaden_credit_model.xlsx](results/maaden_credit_model.xlsx). Formulas not machine-verified in a spreadsheet engine (`docs/decisions.md` section 22).

**Caveats**

- EBITDA is flat at FY25 (or a fixed multiple of it). Not a forecast.
- No EBITDA from new capacity: capex adds debt but earns nothing inside the horizon, although Phosphate 3 Phase 1 is due online by end-2026 (Q2-26 release p.1). This drives breach at high capex more than price risk does (audit F3). A switchable Phosphate 3 ramp with an ASSUMPTION capacity is reported beside the base (decision 59).
- Refinancing is assumed: maturities roll, so gross debt moves with free cash flow only.
- FY25 audited balance sheet. The H1-26 interim is in `source/` but not ingested (leverage on it is about 1.38x by the audit's arithmetic, `docs/AUDIT.md` F2).
- Covenants are undisclosed. 3.0x is the top of management's target range, a management ceiling and not a covenant.

### Funding gap (cash + time deposits + undrawn facilities)

Funding is capped at today's stock of 25,252.97 (SAR m). A funding gap is flagged when the cumulative deficit since 31-Dec-25 exceeds it. The cap is a stock, not an annual allowance, because a facility drawn this year is not available next year. No new facilities are assumed, all cash counts as usable, and maturities are still assumed refinanced. The debt path itself is unchanged; this is a flag.

| EBITDA scenario | Funding-gap breakeven capex (SAR m a year) | First gap year | Leverage at end-2030 |
|---|---|---|---|
| FY25 EBITDA flat | 16,822 | 2030 | 2.90x |
| x0.9 | 15,448 | 2030 | 3.22x |
| x0.8 | 14,074 | 2030 | 3.63x |

| Capex (SAR m a year) | P(funding gap by 2030), 95% CI, stochastic paths |
|---|---|
| 0 | 0.0% [0.0, 0.0] |
| 15,500 | 46.5% [46.2, 46.9] |
| 22,000 | 83.1% [82.5, 83.8] |

Full grid: [results/tables/credit_mc_capex_grid.csv](results/tables/credit_mc_capex_grid.csv). The same model caveats apply as in the stochastic layer below.

### Stochastic layer (Tier 2)

The same waterfall, run on 10,000 antithetic paths (seed 42) with common random numbers across capex. Aluminium, DAP and gold follow correlated zero-drift GBM with annual steps from their FY25 Pink Sheet averages. Annualized sigma: aluminum 0.159, dap 0.235, gold 0.123. Each commodity moves its segment's EBITDA on FY25 production. The table below is at pass-through 1.0 (costs fixed, the stress case); `docs/draft_report.md` shows 0.5, 0.75 and 1.0 side by side, and `results/figures/credit_passthrough.png` the full axis.

| Capex (SAR m a year) | Threshold | P(L_2030 > x), 95% CI | P(max L > x), 95% CI |
|---|---|---|---|
| 2026 guidance (15,500) | 2.5x | 56.1% [55.6, 56.6] | 62.9% [62.2, 63.5] |
| Tier 1 breakeven (15,639) | 2.5x | 56.6% [56.1, 57.1] | 63.3% [62.6, 63.9] |
| 2026 guidance (15,500) | 3.0x | 51.0% [50.6, 51.3] | 56.6% [56.1, 57.1] |
| Tier 1 breakeven (17,113) | 3.0x | 56.7% [56.2, 57.2] | 62.3% [61.7, 62.9] |

These are model outputs under the assumptions below, not forecasts of a breach. Simulated 2030 EBITDA has a median of 14,116 and a 5th to 95th percentile range of 2,016 to 36,862 (SAR m), a far wider range than the deterministic scenarios above.

![Breach probability against capex](results/figures/credit_mc_breach_vs_capex.png)

Breach curve, capex held at 2026 guidance (assumption): [figure](results/figures/credit_mc_breach_curve.png), [table](results/tables/credit_mc_breach_curve.csv).

**Caveats**

- Zero drift and no mean reversion: price shocks persist, so the spread keeps widening over five years. Unit-root tests do not reject this, but they have low power (`docs/decisions.md` section 25).
- No new-capacity EBITDA in the base: capex adds debt but earns nothing inside the horizon. The Phosphate 3 ramp switch (decision 59) is a sensitivity.
- Pass-through is not estimated: quarterly regressions cannot pin it (`passthrough_regression`), so results span 0.5 to 1.0. FY25 production is held constant, so there is no volume response.
- Refinancing is assumed, as in the deterministic core.
- Sigma is monthly volatility x sqrt(12), which is below the 12-month volatility in the same data (`docs/decisions.md` section 25). Each annual price is one GBM step used as a full-year average.
- DAP returns have fat tails; normality is rejected for DAP but not for aluminium or gold.
- The start point is the FY25 average, not current prices.

## Price-module prototype (v0.1)

A 12-month aluminium price module, built first as a prototype. It has no cash-flow waterfall and is not the credit result above.

### What v0.1 does

- Aluminium price: GBM, zero drift, fit on Pink Sheet monthly prices (sigma = 0.1590), 10,000 paths with antithetic pairs, 12 monthly steps from 2026-10-01.
- Aluminium EBITDA: unit-cost model (b = 1.0632, c = 2,208 USD/t produced), calibrated on H1-26.
- LTM EBITDA from 12 months of history (reported quarters, then model on actual prices) plus simulated months.
- Group EBITDA two ways: `fixed` (non-Al LTM held constant, lower bound on volatility) and `scaled` (Al LTM / Al share, upper bound).
- Net debt held at the 31-Dec-25 audited value, excluding leases (21,626.45 SAR m).
- Quarterly covenant-style test (months 3, 6, 9, 12) at 2.5x and 3.0x.

### What v0.1 does not do

- No other commodities, no correlation, no OU, no disruptions, no policies.
- No cash-flow waterfall: net debt does not move (no capex, interest, tax, dividends).
- Thresholds are analyst assumptions; covenant levels are not disclosed.
- Net debt anchor is 31-Dec-25; the H1-26 interim is in `source/` but not ingested. The reported-basis leverage divides Dec-25 net debt by LTM-to-Jun-26 EBITDA, a period mismatch.
- The unit-cost model does not back-test well outside H1-26 (below).

### Results (seed 42, git d7b62c8)

Current leverage: fixed 1.305x, scaled 1.277x, reported-basis (LTM to Q2-26) 1.317x.

| | fixed | scaled |
|---|---|---|
| P(breach 2.5x), quarterly test (95% CI) | 0 of 10,000 (p < 0.0006) | 0.1449 [0.1386, 0.1512] |
| P(breach 3.0x), quarterly test | 0 of 10,000 (p < 0.0006) | 0.0661 [0.0614, 0.0708] |
| P(breach 2.5x), annual test | 0 of 10,000 (p < 0.0006) | 0.1449 [0.1386, 0.1512] |
| P95 leverage, month 12 | 1.599x | 3.197x |
| Median leverage, month 12 | 1.415x | 1.713x |

![month-12 leverage](results/figures/v01_hist.png)

Margin back-test (model at period-average Pink Sheet price, Q = production, SAR m):

| Period | Predicted | Actual | Error |
|---|---|---|---|
| Q4-25 | 774 | 1,617 | -52.1% |
| Q3-25 | 532 | 755 | -29.6% |
| FY25 | 2,211 | 3,842 | -42.5% |
| FY24 | 1,346 | 2,950 | -54.4% |

## How to run

```
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # Python 3.11+
pytest
python scripts/run_all.py        # writes results/*.json, tables, figures and the Excel model
python scripts/run_all.py --full # also recomputes the overnight items Q2-Q14 (a few minutes)
python scripts/build_readme.py   # regenerates this file from the result files
```

`run_all.py` never fetches data. Inputs are in `inputs/` (sourced, see `assumptions.csv`); modeling choices in `docs/decisions.md`.

## AI assistance
AI credit: Anthropic's Claude (Claude Code and claude.ai) wrote the code and tests and drafted the documents. I chose the question, sourced and checked every input against Ma'aden's filings (page references in inputs/assumptions.csv), and made the modeling decisions (logged with reasons in docs/decisions.md). The full AI transcripts are attached to the Gradescope submission; they are not in this repository.
