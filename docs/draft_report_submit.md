---
title: "How Much Capex Can Ma'aden's Balance Sheet Carry? A Monte Carlo Credit Stress Test"
subtitle: "INDENG 174 Project, Draft Report"
author: "Salman Koshy"
date: "November 30, 2026"
---

**Code:** https://github.com/salmankoshy/maaden. The public `main` branch holds the deterministic credit core. The simulation code used for this draft is on the `final` branch and will be merged before the final report.

## Summary

Ma'aden, Saudi Arabia's state-backed mining company, plans a large multi-year capex program while its earnings depend on three volatile prices: aluminium, phosphate fertilizer (DAP) and gold. This project asks a lender's question: how much constant annual capex can the balance sheet carry over 2026 to 2030 before net debt to EBITDA rises above 3.0x, and which policies buy the most headroom? I built a debt waterfall from Ma'aden's audited FY2025 statements and drove it with correlated commodity price simulations (10,000 antithetic paths, seed 42), using common random numbers to compare capex levels and policies.

The main finding so far is that the answer depends less on any policy than on one cost assumption the filings do not pin down: how much of a commodity price move reaches EBITDA ("pass-through"). Across the plausible range, the largest capex that keeps the probability of breaching 3.0x at or below 5% lies between roughly SAR 0 and 9.5bn a year, well below the SAR 15.5bn 2026 guidance. That gap is overstated, because the model gives new capex no new EBITDA. Fixing that, and pinning down pass-through, is the work to the final report.

## 1. Problem and motivation

At 31 December 2025, Ma'aden's net debt was SAR 21,626m against FY2025 EBITDA of SAR 16,159m, so leverage was 1.34x (net debt excludes leases, matching the company's own definition, which reports 1.3x). Management's stated target range is 2.0x to 3.0x. Loan covenant levels are not disclosed (FY25 financial statements, Note 35.13), so I treat 3.0x as a management ceiling, not a covenant.

A simple deterministic test already shows the tension. If EBITDA stayed flat at the FY2025 level, leverage would reach 3.0x by 2030 at a constant capex of SAR 17,113m a year, about 10% above the 2026 guidance of SAR 15,500m. If EBITDA were 20% lower, the breakeven would fall to SAR 12,596m. EBITDA does not stay flat, because it moves with commodity prices, so the real question is probabilistic: for a given capex level, how likely is a breach, and how much does that likelihood depend on assumptions we cannot observe directly?

The timing is relevant. Ma'aden's Q2 2026 DAP output fell 28% year on year, which the company attributed to sulfur supply and logistics, and which coincided with the 2026 disruption of shipping through the Strait of Hormuz. Group EBITDA still rose 3% year on year because DAP prices rose. That is exactly the interaction between volumes, prices and costs this model is built to stress.

## 2. Data

All financial inputs come from Ma'aden's public filings, recorded with source and page in `inputs/assumptions.csv`:

- FY2025 audited consolidated financial statements (Integrated Report 2025): borrowings, cash, leases, maturity profile (Note 35.10), currency split (Note 35.11), fixed and floating debt (Note 46.1.2), commodity price sensitivity (Note 46.1.3), D&A, tax, zakat and severance fees, capex.
- Quarterly results releases for Q3 2025, FY2025, Q1 2026 and Q2 2026: segment revenue and EBITDA, production volumes, realized prices.
- Monthly commodity prices from the World Bank Pink Sheet (aluminium, DAP, gold, 2010 onward) and US CPI for real-price models.

Key balance-sheet facts used throughout: 70.4% of debt principal is floating rate (the sukuk and the SIDF loans are fixed, and no interest-rate swaps were held at year end); 47.1% of drawn debt is in US dollars; SAR 7.6bn, or 23% of principal, matures in 2030; liquidity (cash, time deposits and undrawn facilities) is SAR 25.3bn.

## 3. Analytic methods

**Debt waterfall.** Each year: EBITDA, minus interest on opening debt, minus tax at the effective rate (floored at zero), minus capex and minority dividends, gives free cash flow; debt absorbs any shortfall. Maturities are assumed to be refinanced. Leverage is $L_t = (D_t - \text{cash})/\text{EBITDA}_t$, and breakeven capex is found by bisection.

**Segment EBITDA under price shocks.** For each segment,
$$
\text{EBITDA}_t = \text{EBITDA}_{\text{FY25}} + \beta \cdot \text{(revenue slope)} \cdot (P_t - P_{\text{FY25}}),
$$
where $\beta$ is the pass-through, the share of a revenue change that reaches EBITDA. $\beta = 1$ means costs are fixed, so a price fall hits EBITDA in full.

**Why pass-through is an axis, not a number.** I tried to estimate $\beta$ by regressing quarterly segment EBITDA on price times volume. With only four to six quarters, the 95% confidence intervals are far too wide to use: aluminium 0.65 (from -0.32 to 1.63), phosphate 1.52 (from -2.13 to 5.17), gold 0.83 (from -0.05 to 1.72). I therefore report every result at $\beta$ = 0.5, 0.75 and 1.0 on the same random draws, so differences across $\beta$ are paired. A second source points the same way for aluminium and gold but not for phosphate: the company's own sensitivity note (Note 46.1.3, effect of a 10% price move on profit) implies $\beta \approx 0.92$ for aluminium, 1.0 for gold and only 0.17 for phosphate. The note does not state its price or volume basis, so I report this "filing-calibrated" case alongside the axis rather than as the base.

**Price models.** The base model is zero-drift correlated geometric Brownian motion (GBM), with volatilities and correlations estimated from monthly log returns since 2010. As a model-risk check I fit a mean-reverting Ornstein-Uhlenbeck (AR(1)) model to CPI-deflated log prices with a small-sample bias correction. Augmented Dickey-Fuller tests support mean reversion for aluminium only (p = 0.006), not DAP (p = 0.07) or gold (p = 0.94). Input diagnostics (Q-Q plots and Kolmogorov-Smirnov tests on returns) are reported with the code.

**Policies.** (1) A zero-cost aluminium collar priced with Black-76: floor at 90% of the forward, call strike solved so the premiums match (USD 3,437/t at the October 2026 spot), plus an arithmetic-average (Asian) version priced by Monte Carlo with the geometric-average closed form as a control variate. (2) Capex deferral: defer part of next year's capex when leverage crosses a trigger. (3) Interest-rate swaps, with floating rates simulated by a Vasicek model fitted to SOFR. The riyal's dollar peg ties Saudi rates to US rates, so SOFR captures the common factor; the SAIBOR spread is not modeled.

**Export disruptions.** Compound Poisson outages with exponential (and, as a check, triangular) durations, applied as a scenario grid informed by four historical events. Frequencies are not calibrated.

**Selection and optimization.** The capex frontier is the largest constant capex whose 95% upper confidence bound on breach probability is at or below the limit (5% or 10%), found on a capex grid by sample average approximation and re-checked on a fresh random stream and at doubled sample size. Policy configurations (18 of them) are screened with subset selection and the Kim-Nelson fully sequential procedure with a 1-percentage-point indifference zone, following Lectures 13 to 15.

## 4. Simulation design

- **Common random numbers.** One pre-drawn array of standard normals is used for every capex level, policy and $\beta$ value, so comparisons are paired and their confidence intervals are tight.
- **Antithetic variates.** Paths come in pairs $(Z, -Z)$. Confidence intervals are computed from the pair means, not the individual paths, because the two paths in a pair are dependent. A zero-hit proportion gets the rule-of-three upper bound $3/(n/2)$.
- **Sample sizes.** 10,000 paths for the main runs and 100,000 for the frontier, seed 42. A pilot run sized the required $n$ with $n \ge z^2 \hat\sigma^2 / \varepsilon^2$ (Lectures 10 to 11).
- **Variance reduction, measured at equal $n$ ($\beta$ = 1.0).** Antithetic sampling helps at guidance capex (variance reduction factor 3.7) but barely in the zero-capex tail (1.06). Common random numbers reduce the variance of a SAR 500m capex comparison by a factor of 26.5. The geometric control variate reduces Asian-option pricing variance by a factor of 583. Cross-entropy importance sampling reduces the standard error of the rare zero-capex breach probability by 4.5x at $\beta$ = 0.75 and 2.4x at $\beta$ = 1.0.
- **Validation.** A rolling-origin backtest refits the price models monthly on 10-year windows and checks whether realized prices fall inside the simulated 12-month 5th to 95th percentile band (target 90%). The whole pipeline reproduces byte-identical results from a fresh clone.

## 5. Primary results and impact

**Result 1: pass-through matters more than any policy.**

| Probability leverage exceeds 3.0x by 2030 (95% CI) | $\beta$ = 0.50 | $\beta$ = 0.75 | $\beta$ = 1.00 (costs fixed) | Filing-calibrated |
|---|---|---|---|---|
| Zero capex | 0.00% (0.00 to 0.06%) | 0.29% (0.18 to 0.40%) | 5.22% (4.80 to 5.64%) | 0.00% (0.00 to 0.06%) |
| Capex SAR 15.5bn a year (2026 guidance level) | 46.45% (46.06 to 46.84%) | 52.70% (52.27 to 53.13%) | 56.57% (56.06 to 57.08%) | 42.79% (42.30 to 43.28%) |

| Capex frontier (largest capex with breach probability at or below the limit) | $\beta$ = 0.50 | $\beta$ = 0.75 | $\beta$ = 1.00 | Filing-calibrated |
|---|---|---|---|---|
| 5% limit, no policy | SAR 9.2bn | SAR 4.9bn | none | SAR 9.5bn |
| 10% limit, no policy | SAR 10.4bn | SAR 6.7bn | SAR 2.7bn | SAR 10.5 to 11.0bn |

The first three columns come from the 100,000-path frontier run; the filing-calibrated column comes from the 10,000-path capex grid in SAR 0.5bn steps and has not yet been re-run at 100,000 paths.

At $\beta$ = 1.0, even zero capex sits at about a 5% breach probability (two independent 1-million-path runs give 5.04% and 5.06%). Setting DAP volatility to zero removes almost all of it (0.00%), so this is a phosphate-cost assumption, not a finding about Ma'aden's balance sheet. The paired difference in zero-capex breach probability between $\beta$ = 1.0 and 0.5 is +5.22 points (95% CI +4.80 to +5.64).

![Breach probability versus constant annual capex at three pass-through values](../results/figures/credit_passthrough.png)

**Result 2: deferral works, collars and swaps barely move the needle.** Changes in breach probability against no policy, paired on the same draws:

| Policy (capex level) | $\beta$ = 0.50 | $\beta$ = 0.75 | $\beta$ = 1.00 |
|---|---|---|---|
| Defer 50% of capex above 2.0x (16bn) | -19.97 pts | -9.73 pts | -5.27 pts |
| 75% aluminium collar (15.5bn) | -0.29 pts (n.s.) | -0.30 pts | -0.37 pts |
| 50% pay-fixed swap (16bn) | +0.08 pts (not significant) | +0.04 pts (n.s.) | +0.04 pts (n.s.) |
| Outages 0.5 a year, 12-month mean, 50% volume haircut (16bn) | +41.24 pts | +32.84 pts | +25.99 pts |

Deferral is not free: at 16bn and $\beta$ = 1.0 it forgoes about SAR 163m of EBITDA a year and leaves a mean deferred backlog of SAR 12.7bn at 2030. Collars help little because they cover only aluminium, while DAP drives most of the downside. Long outages are the largest effect in the grid, but their frequencies are not calibrated.

**Result 3: model risk.** At zero capex and $\beta$ = 1.0, breach probability is 5.22% under GBM but 0.32% under the mean-reverting model. The GBM bands cover realized prices less often than the 90% target in the rolling backtest: aluminium 83%, DAP 77%, gold 68%. GBM therefore understates price risk in some periods, and the conclusions should be read across both price models.

**Impact.** At every pass-through value tested, constant capex at the 2026 guidance level is above even the 10% frontier, with or without the policies tested. If that holds after the corrections below, Ma'aden's plan depends on either new EBITDA from the projects, deferral flexibility, or headroom above its own 3.0x ceiling. For a lender, the most valuable next input is the cost split that pins down pass-through.

## 6. Limitations

- **New capacity earns nothing in the model.** Capex adds debt but no EBITDA, which overstates breach at high capex. This is the largest bias in the current results.
- The model starts from the FY2025 audited balance sheet; the H1 2026 interim implies leverage of about 1.38x.
- Pass-through is not identified from the filings, so results are reported on an axis.
- The liquidity cap assumes the revolving credit facility maturing in December 2027 is renewed.
- Hedging is modeled as free under zero drift, so the selection procedure cannot rank hedge ratios on cost.
- SOFR is used as a proxy for SAIBOR; collar pricing uses historical rather than implied volatility.
- A few tail-quantile intervals still use an iid formula and will be recomputed on pair means.

## 7. Work to be done before the final report (December 16)

| By | Task |
|---|---|
| Dec 2 | In-class presentation of these results |
| Dec 6 | Add new-capacity EBITDA from a project schedule (Phosphate 3 ramp) and named capex cases (FY2025 actual SAR 6.9bn, H1 2026 run-rate) |
| Dec 8 | Resolve the phosphate pass-through basis in Note 46.1.3 and source the cost-of-sales split; decide whether the filing-calibrated case becomes the base |
| Dec 9 | Re-anchor to the H1 2026 balance sheet as a sensitivity; make the liquidity cap time-varying around the 2027 facility maturity |
| Dec 10 | Recompute the remaining iid intervals on pair means; add confidence intervals to the remaining point estimates |
| Dec 12 | Final report: design decisions, challenges, alternatives and trade-offs, reasonableness checks, fit to IEOR, how to run the code |
| Dec 15 | Record the 10-minute video |

## Appendix A. Sources

- Ma'aden, Integrated Report 2025 (audited consolidated financial statements), Notes 35, 46 and 47.
- Ma'aden results releases: Q3 2025 (6 Nov 2025), FY2025 (5 Mar 2026), Q1 2026 (3 May 2026), Q2 2026 (9 Aug 2026).
- World Bank Commodity Price Data (Pink Sheet), monthly, 2026 release.
- US CPI (FRED CPIAUCSL); SOFR (FRED).
- Course materials: INDENG 174 Lectures 10 to 15 (sample size, input modeling, comparing systems, ranking and selection, simulation optimization); IEOR 221 Modules 4, 5, 8 to 10 (swaps, collars, Black-76, Asian options, variance reduction).

## Appendix B. AI assistance

I used Anthropic's Claude (Claude Code for code and tests, Claude chat for review and extracting figures from the filings). I chose the question, checked inputs against the filings, and made the modeling decisions, which are logged with reasons in `docs/decisions.md`. Full transcripts are attached as required.
