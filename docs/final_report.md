---
title: "How Much Capex Can Ma'aden's Balance Sheet Carry? A Monte Carlo Credit Stress Test"
subtitle: "INDENG 174 Final Project Report"
author: "Salman Koshy"
date: "December 2026"
---

**Code:** https://github.com/salmankoshy/maaden (branch `final`). Every number in this report comes from `results/credit.json`; `docs/final_report_generated.md` lists each one next to its key. Every input is in `inputs/assumptions.csv` with its source and page, and each modeling choice has a numbered entry in `docs/decisions.md`.

## 1. Summary

Ma'aden, Saudi Arabia's state-backed mining company, plans a large multi-year capex program while its earnings depend on three volatile prices: aluminium, phosphate fertilizer (DAP) and gold. I asked a lender's question. How much constant annual capex can the balance sheet carry over 2026 to 2030 before net debt to EBITDA rises above 3.0x, and which policies buy the most headroom? I built a debt waterfall from Ma'aden's audited FY2025 statements and drove it with correlated commodity price simulations (10,000 antithetic paths for the capex grid and 100,000 for the frontier search, seed 42). Every capex level, policy and sensitivity uses the same pre-drawn shocks, so every comparison is paired.

The answer depends less on any policy than on one cost assumption that the filings do not pin down: the share of a commodity revenue change that reaches EBITDA, which I call pass-through. With volatilities and correlations estimated from monthly price changes (the base), the largest capex that keeps the probability of breaching 3.0x at or below 5% is SAR 9.2bn a year at pass-through 0.5, SAR 4.9bn at 0.75, and none at 1.0. That "none" is a knife-edge, not a finding that zero capex is unsafe: over 2,000,000 paths zero capex breaches 5.05% (5.02 to 5.08%), 0.05 points over the limit, and with each segment's EBITDA floored at zero, a proxy for curtailing a loss-making plant, the frontier at 1.0 is 0.5bn. Estimated from 12-month changes, aluminium and DAP move together far more (correlation 0.67 against 0.09), and the same frontier falls to SAR 6.8bn, 0.9bn and none; at 1.0 zero capex then breaches 17.69%, well clear of the limit. I report the frontier as the range between the two calibrations: SAR 6.8 to 9.2bn at 0.5 and 0.9 to 4.9bn at 0.75. The monthly base understates joint downside risk, which matches the backtest, where the simulated price bands covered realized prices less often than they claim. The 2026 guidance level of SAR 15.5bn a year is above even the 10% frontier at every pass-through and calibration I tested. FY2025 actual capex was SAR 6.9bn, less than half of guidance, and at that level the breach probability ranges from 0.71% to 22.60% across pass-through.

Two checks cut against the headline. Starting the price paths from 2026 spot prices instead of FY2025 averages lowers guidance-capex breach at 0.75 from 52.70% to 25.09%, because all three prices are above their 2025 averages. Letting new capex earn a 10% return from two years after it is spent lowers it to 35.73%. Guidance stays above the 10% frontier in both. Hedging and deferral move the frontier by less than pass-through or calibration does. For a lender the most valuable next input is the cost split that pins down pass-through.

## 2. Problem and motivation

At 31 December 2025, Ma'aden's net debt was SAR 21,626m against FY2025 EBITDA of SAR 16,159m, so leverage was 1.34x. Net debt excludes leases, which matches the company's own definition and its reported 1.3x. Management's stated target range is 2.0x to 3.0x. Loan covenant levels are not disclosed (FY25 financial statements, Note 35.13), so I treat 3.0x as a management ceiling, not a covenant.

I framed this as a lender's question because the starting balance sheet is not the risk. At FY2025 net debt, EBITDA would need to fall about 55% (55.4% exactly) before leverage reached 3.0x. A price shock alone rarely does that. Breach risk comes from capex funded with new debt, which raises the numerator every year that capex exceeds free cash flow. The useful output is therefore not one breach probability but the largest capex that keeps the breach probability at or below a limit. That is a chance-constrained problem: choose the largest capex $s$ such that $P(\max_t L_t(s) > 3.0) \le 5\%$, where the probability can only be estimated by simulation.

A deterministic check already shows the tension. If EBITDA stayed flat at the FY2025 level, leverage would reach 3.0x by 2030 at a constant capex of SAR 17,113m a year, about 10% above the 2026 guidance of SAR 15,500m. If EBITDA were 20% lower, the breakeven would fall to SAR 12,596m. EBITDA does not stay flat, so the real question is probabilistic.

The timing matters. Ma'aden's Q2 2026 DAP output fell 28% year on year, which the company attributed to sulfur supply and logistics, and which coincided with the 2026 disruption of shipping through the Strait of Hormuz. Group EBITDA still rose because DAP prices rose. That interaction between volumes, prices and costs is exactly what this model stresses.

## 3. Data

All financial inputs come from Ma'aden's public filings, recorded with source and page in `inputs/assumptions.csv`. The PDFs are not committed; `source/README.md` lists each one with its public download link, retrieval date and SHA-256, so a reader can fetch the same file and check a page citation:

- FY2025 audited consolidated financial statements (Integrated Report 2025): borrowings, cash, leases, maturity profile (Note 35.10), currency split (Note 35.11), fixed and floating debt (Note 46.1.2), commodity price sensitivity (Note 46.1.3), D&A, tax, zakat, severance fees and capex.
- The H1 2026 condensed interim financial statements, used only for the H1-26 re-anchor sensitivity.
- Quarterly results releases for Q3 2025, FY2025, Q1 2026 and Q2 2026: segment revenue and EBITDA, production volumes and realized prices.
- Monthly commodity prices from the World Bank Pink Sheet (aluminium, DAP and gold, 2010 onward), US CPI for the real-price model, and SOFR for the rate model. These are committed snapshots; the pipeline never downloads anything.

Key balance-sheet facts used throughout: 70.4% of debt principal is floating rate, because the sukuk and the SIDF loans are fixed and no interest-rate swaps were held at year end. 47.1% of drawn debt is in US dollars. Liquidity (cash, time deposits and undrawn facilities) is SAR 25.3bn.

Before the final results were written, the inputs that an independent audit had flagged were checked against the PDFs line by line (`docs/input_verification.md`). Every value matched. Two items needed a judgment rather than a correction. The sukuk row in Note 35.11 is labelled "(SAR)" but the issuance note says it is a USD 1.5bn issue, so I classify it as USD. The 2026 capex guidance is SAR 15,500m in the FY2025 release but "approximately USD 4.2 billion" (SAR 15,750m) in the Q1 2026 release; I kept 15,500 as the base marker and report 15,750 as a named case.

Some inputs have no filing source. Each is labelled ASSUMPTION or ANALYST in `assumptions.csv` and has a reason in `docs/decisions.md`. The ones that move results are the 3.0x ceiling, the pass-through axis and the Phosphate 3 capacity and ramp.

## 4. Methods

**Debt waterfall.** Each year, EBITDA minus interest on opening debt, minus tax at the effective rate (floored at zero), minus capex and minority dividends, gives free cash flow. Debt absorbs any shortfall and maturities are refinanced. Leverage is $L_t = (D_t - \text{cash}_t)/\text{EBITDA}_t$, tested at each 31 December from 2026 to 2030. Breakeven capex is found by bisection.

**Segment EBITDA under price shocks.** For each segment,
$$
\text{EBITDA}_t = \text{EBITDA}_{\text{FY25}} + \beta \cdot \text{(revenue slope)} \cdot (P_t - P_{\text{FY25}}),
$$
where the revenue slope is FY2025 production times the realized price basis times the exchange rate, and $\beta$ is pass-through. $\beta = 1$ means costs are fixed, so a price fall hits EBITDA in full. I report every result at $\beta$ = 0.5, 0.75 and 1.0 on the same draws, plus a case calibrated to Note 46.1.3 (section 6.3).

**Price models.** The base model is zero-drift correlated geometric Brownian motion (GBM), with volatilities and correlations estimated from monthly log returns since 2010. Because the leverage test is annual, I also run an annual-scale calibration estimated from overlapping 12-month log changes, reported beside the base as a second column. As a model-risk check I fit a mean-reverting Ornstein-Uhlenbeck (AR(1)) model to CPI-deflated log prices with a small-sample bias correction. Input diagnostics include Q-Q plots and Lilliefors tests on returns. Lilliefors rejects normal monthly returns for DAP, the main driver (p = 0.001, excess kurtosis 4.9 over 201 returns), so lognormal shocks understate DAP's fat tails. That is one more reason the price model is too calm (section 6.5).

**Policies.** (1) A zero-cost aluminium collar priced with Black-76, with the floor at 90% of the forward and the call strike solved so the premiums match, plus an arithmetic-average (Asian) version priced by Monte Carlo with the geometric-average closed form as a control variate. (2) Capex deferral, which defers part of next year's capex when leverage crosses a trigger. (3) Interest-rate swaps, with floating rates simulated by a Vasicek model fitted to SOFR. The riyal's dollar peg ties Saudi rates to US rates, so SOFR captures the common factor.

**Export disruptions.** Compound Poisson outages with exponential durations (triangular as a check). One case uses the frequency the cited history supports: three long Gulf or Red Sea shipping disruptions in 45 years (the tanker war from 1981, the Red Sea attacks from 2023 and the 2026 Hormuz closure, listed in `inputs/disruption_events.csv`), 0.067 a year. Three events are a thin sample: the exact Poisson 95% interval for the rate is 0.014 to 0.195 a year, so the rate is known only to within a factor of about 14. A once-every-two-years case is kept as a stress scenario.

**Selection and optimization.** The capex frontier is the largest constant capex whose 95% upper confidence bound on breach probability is at or below the limit (5% or 10%). It is found by sample average approximation on a capex grid and re-checked on a fresh random stream and at doubled sample size. Eighteen policy configurations are compared at guidance capex, where they differ, with subset selection and the Kim-Nelson fully sequential procedure on batch means of antithetic pairs, with a 1-percentage-point indifference zone (section 6.4).

## 5. Simulation design and major design decisions

**Simulation design.**

- **Common random numbers.** One pre-drawn array of standard normals is used for every capex level, policy, pass-through value and sensitivity, so comparisons are paired and their confidence intervals are tight.
- **Antithetic variates.** Paths come in pairs $(Z, -Z)$. Only the $n/2$ pair means are independent, so every interval is computed on pair means. Proportions use a normal interval on pair means; quantiles use a bootstrap that resamples whole pairs; a zero-hit proportion gets the rule-of-three upper bound $3/(n/2)$.
- **Sample sizes.** 10,000 paths for the capex grid and sensitivities, 100,000 for the frontier search and the filing-calibrated check, and two independent 1,000,000-path runs for the zero-capex edge case. A pilot of $n_0 = 100$ antithetic paths at guidance capex and $\beta$ = 1.0 sized the grid with $n \ge z^2 \hat\sigma^2 / \varepsilon^2$: for $\varepsilon$ = 0.5 points it asked for 12,576 antithetic paths against 38,044 independent ones. The pilot's own variance estimate is uncertain, and its range for the requirement is 8,776 to 19,528 paths; the grid uses 10,000, inside that range but below the point estimate. The realized accuracy at guidance capex is $\hat\alpha$ = 56.57% $\pm$ 0.51 points at $\beta$ = 1.0 and 52.70% $\pm$ 0.43 points at 0.75, each with approximately 95% confidence. So the 0.5-point target is met at 0.75 and missed by 0.01 points at 1.0. The frontier search, where precision matters most, uses 100,000 paths.
- **Variance reduction, measured at equal $n$ ($\beta$ = 1.0).** Antithetic sampling helps at guidance capex (variance reduction factor 3.7 (3.6 to 3.8)) but barely in the zero-capex tail (1.06 (1.04 to 1.07)). Common random numbers reduce the variance of a SAR 500m capex comparison by a factor of 26.5 (26.1 to 26.9). The geometric control variate reduces Asian option pricing variance by a factor of 583 (578 to 588). Importance sampling reduces the variance of breach probabilities at 3.0x by a factor of 3.7 to 5.6 at $\beta$ = 1.0, depending on capex. It fails its diagnostics at $\beta$ = 0.5 and at low capex at 0.75, and those estimates are not used (section 9(c)).
- **Validation.** A rolling-origin backtest refits the price models every month on 10-year windows and checks whether realized prices fall inside the simulated 12-month 5th to 95th percentile band. Each sample average approximation frontier is re-estimated on a fresh random stream and at doubled sample size (section 6.1). The whole pipeline reproduces byte-identical tables from a fresh clone.

**Major design decisions.** Each has a plain-language reason in `docs/decisions.md`; the section number is in brackets.

- **Leverage ceiling, not covenant** [7, 21]. Covenant levels are not disclosed, so 3.0x, the top of management's target range, is a ceiling. 2.5x is a second threshold.
- **Annual waterfall, 2026 to 2030** [12, 13, 21]. The leverage target is reported annually, and monthly steps add noise rather than decisions.
- **Constant capex on a grid** [23, 52, 60]. The filings give no project-by-project schedule, so capex is a constant annual amount from 0 to 22bn, with guidance, FY2025 actual and the H1 2026 run-rate as named points.
- **Correlated zero-drift GBM** [9, 25, 47]. Unit-root tests do not reject a random walk for DAP and gold, and zero nominal drift avoids an unsourced inflation forecast.
- **Monthly calibration as the base, annual-scale beside it** [65]. Monthly returns give the most data; 12-month changes match the annual test but rest on about 16 non-overlapping years, so I show both and report the frontier as a range.
- **Pass-through as an axis** [43, 55, 58]. Regression cannot identify it (section 9) and the filing note measures something else, so I show the whole range.
- **Upper-confidence-bound frontier** [39, 54]. A lender wants confidence that the limit holds, not a coin flip at the edge (section 9).
- **FY2025 audited base** [62]. The H1 2026 interim is newer but unaudited, so it is a labelled sensitivity.
- **Phosphate 3 ramp switchable and off in the base** [59]. Its timing is sourced but its size is not.

## 6. Results

### 6.1 Pass-through matters more than any policy

*Table 1. Probability that leverage exceeds 3.0x in any year to 2030, at zero and guidance capex, monthly and annual-scale calibration (10,000 paths).*

| P(leverage exceeds 3.0x by 2030) (95% CI) | Zero capex, monthly (base) | Zero capex, annual-scale | Guidance 15.5bn, monthly (base) | Guidance 15.5bn, annual-scale |
|---|---|---|---|---|
| $\beta$ = 0.50 | 0.00% (0.00 to 0.06%) | 0.00% (0.00 to 0.06%) | 46.45% (46.06 to 46.84%) | 52.47% (52.11 to 52.83%) |
| $\beta$ = 0.75 | 0.29% (0.18 to 0.40%) | 4.00% (3.62 to 4.38%) | 52.70% (52.27 to 53.13%) | 57.62% (57.11 to 58.13%) |
| $\beta$ = 1.00 (costs fixed) | 5.22% (4.80 to 5.64%) | 17.69% (17.03 to 18.35%) | 56.57% (56.06 to 57.08%) | 60.98% (60.40 to 61.56%) |
| Note 46.1.3 case | 0.00% (0.00 to 0.06%) | not run | 42.79% (42.30 to 43.28%) | not run |

*Table 2. Largest constant capex meeting the 5% and 10% limits, no policy, monthly and annual-scale calibration (100,000 paths).*

| Capex frontier, no policy, SAR bn a year (UCB to LCB) | 5% limit, monthly (base) | 5% limit, annual-scale | 5% frontier reported (range) | 10% limit, monthly (base) | 10% limit, annual-scale |
|---|---|---|---|---|---|
| $\beta$ = 0.50 | 9.2 to 9.3 | 6.8 to 6.9 | 6.8 to 9.2 | 10.4 to 10.5 | 8.2 to 8.3 |
| $\beta$ = 0.75 | 4.9 to 5.1 | 0.9 to 1.0 | 0.9 to 4.9 | 6.7 to 6.9 | 3.2 to 3.3 |
| $\beta$ = 1.00 | none (LCB 0.1) | none | none | 2.7 to 2.8 | none |
| Note 46.1.3 case | 9.9 to 10.0 | not run | 9.9 to 10.0 (monthly only) | 11.2 | not run |

The breach table uses 10,000 paths and the frontier table 100,000. The frontier is the largest capex whose upper confidence bound meets the limit; the second number is the same search on the lower bound, which brackets the sampling uncertainty of the frontier. The annual-scale case was not run for the filing-calibrated case.

**Grid runs and frontier runs.** Two kinds of run are compared throughout. The grid runs (the breach tables, and the 500m-step grid frontiers in Tables 5 to 7) use 10,000 paths, seed 42 and a constant interest rate. The frontier search (Tables 2, 3 and 9) uses 100,000 paths on an independent random stream, Vasicek floating rates and bisection, so its frontiers are not rounded down to a 500m step and differ slightly from the grid's. The 100,000-path filing-case check in Table 5 is a third kind: it uses the grid's seed, so its first 5,000 antithetic pairs are exactly the grid's 10,000 paths. That is why the Note 46.1.3 guidance breach is 42.79% (42.30 to 43.28%) at 10,000 paths and 42.11% (41.95 to 42.27%) at 100,000. The intervals do not overlap, but the samples are nested, so overlap is the wrong test. Both numbers come from the same code and model; the right comparison is the first 5,000 pairs against the other 45,000, which gives +0.76 points (+0.23 to +1.28). The same comparison for the three base pass-through cases, at zero and guidance capex, is within 0.10 points every time, with no interval excluding zero. So the filing-case gap is sampling error in one block that happened to run high, about a 2.8-standard-error draw. The 100,000-path value is the one to use, and the 10,000-path grid numbers for the other cases agree with their 100,000-path versions.

"None" at $\beta$ = 1.0 with the monthly calibration is a knife-edge (next paragraph); with the annual-scale calibration it is not, because zero capex breaches 17.69%.

**Calibration.** The base estimates volatility and correlation from 201 monthly log returns (prices from January 2010 to October 2026). Annualized monthly volatility is 0.159 (0.145 to 0.176) for aluminium, 0.235 (0.214 to 0.261) for DAP and 0.123 (0.112 to 0.137) for gold, and the aluminium-DAP correlation is 0.09 (-0.05 to 0.22). The annual-scale case uses 190 overlapping 12-month log changes. Overlap means they carry about 16 non-overlapping years of information, so every annual-scale interval uses n = 16: volatility 0.193 (0.142 to 0.298) for aluminium, 0.272 (0.201 to 0.421) for DAP and 0.168 (0.124 to 0.260) for gold; correlation 0.67 (0.26 to 0.88) for aluminium-DAP, 0.26 (-0.28 to 0.67) for aluminium-gold and 0.12 (-0.40 to 0.58) for DAP-gold. Volatility intervals are chi-square and correlation intervals are Fisher z. The intervals are wide, but the annual-scale aluminium-DAP interval (0.26 to 0.88) lies entirely above the monthly one (-0.05 to 0.22), and calendar-year averages over 2010 to 2025 give 0.85. Over a year the two prices move together much more than month-to-month changes suggest, so a joint fall in both segments is more likely than the base assumes. **The monthly base therefore understates joint downside risk.** This is consistent with the backtest (section 6.5), whose 12-month bands under-cover. Splitting the change at $\beta$ = 0.75 on the 10,000-path grid: annual-scale correlation alone moves the 5% frontier from 4.5bn to 2.5 to 3.0bn, annual-scale volatility alone to 2.5bn, and both together to 0 to 0.5bn.

**Sample average approximation validation.** Each frontier was re-estimated on a fresh stream of 100,000 paths and re-solved at 200,000 paths.

*Table 3. Sample average approximation validation: breach at the frontier on a fresh stream, and the frontier at doubled sample size.*

| No policy unless stated | $s^*$, 100,000 paths | Breach at $s^*$, fresh stream (95% CI) | $s^*$ at doubled n |
|---|---|---|---|
| $\beta$ = 0.50 | 9.20bn | 4.83% (4.70 to 4.96%) | 9.20bn |
| $\beta$ = 0.75 | 4.94bn | 4.86% (4.73 to 4.98%) | 4.94bn |
| $\beta$ = 1.00, zero capex | infeasible | 4.90% (4.77 to 5.03%) | infeasible |
| $\beta$ = 1.00, 75% collar | 0.47bn | 4.79% (4.66 to 4.91%) | 0.49bn |
| Note 46.1.3 case | 9.90bn | 4.92% (4.79 to 5.05%) | 9.90bn |

The fresh-stream point estimates sit just below 5%, as they should at a frontier, and doubling n leaves every $s^*$ unchanged except the $\beta$ = 1.0 collar, which moves by 0.02bn. In the Note 46.1.3 case, however, the fresh-stream upper bound is 5.05%, above the limit. The 9.90bn frontier was certified on the main stream, but a fresh stream does not certify it again at 95% confidence. That is what sits at a frontier: the true breach there is close to 5%, so a new stream's upper bound often lands just above the limit. The Note 46.1.3 frontier should therefore be read as about 9.9bn with a sampling margin of a few hundred million, not as a certified bound; a lender who wants the fresh-stream bound below 5% would take a slightly lower capex.

At $\beta$ = 1.0, even zero capex sits on the 5% limit with the monthly calibration, and at the annual scale it is 17.69%. Two independent 1,000,000-path runs give 5.04% (4.99 to 5.08%) and 5.06% (5.02 to 5.10%). Pooled, that is 5.05% (5.02 to 5.08%): statistically above 5%, but by 0.05 points, which is not a practical difference. With Vasicek rates the pooled value is 5.02% (4.99 to 5.05%) and the interval includes 5%. So "none" at 1.0 means zero capex is on the limit, not that it is unsafe. It also depends on segment EBITDA being unfloored: with each segment's EBITDA floored at zero, zero-capex breach falls to 3.22% (2.88 to 3.56%) and the 5% grid frontier is 0.5 to 1.0bn (section 6.3). Setting DAP volatility to zero removes all of it (0.00%, upper bound 0.006%), so this is a statement about phosphate costs, not about Ma'aden's balance sheet. The paired difference in zero-capex breach between $\beta$ = 1.0 and 0.5 is +5.22 points (+4.80 to +5.64).

![Breach probability versus constant annual capex at three pass-through values](../results/figures/credit_passthrough.png)

*Figure 1. Probability that leverage exceeds 3.0x in any year to 2030 against constant annual capex, at pass-through 0.5, 0.75 and 1.0, on the same 10,000 paths.*

### 6.2 Named capex cases

Guidance capex is more than twice what Ma'aden actually spent. I report the breach probability at the capex levels a reader might have in mind, on the same draws.

*Table 4. Breach probability at the named capex levels, Phosphate 3 ramp off.*

| P(max L > 3.0x), ramp off (95% CI) | Capex, SAR bn a year | $\beta$ = 0.50 | $\beta$ = 0.75 | $\beta$ = 1.00 | Note 46.1.3 case |
|---|---|---|---|---|---|
| FY2025 actual | 6.9 | 0.71% (0.55 to 0.87%) | 10.56% (9.99 to 11.13%) | 22.60% (21.91 to 23.29%) | 0.42% (0.29 to 0.55%) |
| H1 2026 run-rate | 7.5 | 1.38% (1.15 to 1.61%) | 12.68% (12.08 to 13.28%) | 24.94% (24.25 to 25.63%) | 0.76% (0.59 to 0.93%) |
| 2026 guidance | 15.5 | 46.45% (46.06 to 46.84%) | 52.70% (52.27 to 53.13%) | 56.57% (56.06 to 57.08%) | 42.79% (42.30 to 43.28%) |
| Q1 2026 guidance (USD 4.2bn) | 15.75 | 48.60% (48.24 to 48.96%) | 54.09% (53.63 to 54.55%) | 57.37% (56.84 to 57.90%) | 44.58% (44.13 to 45.03%) |

The H1 2026 run-rate simply doubles the half year, so it is a level, not a forecast. At guidance capex the funding need in some year exceeds available liquidity (cash, deposits and undrawn facilities) on 36.61% (36.00 to 37.22%) of paths at $\beta$ = 0.5, 42.93% (42.45 to 43.41%) at 0.75 and 46.54% (46.18 to 46.90%) at 1.0; at FY2025 actual capex it is at most 2.50% (2.20 to 2.80%).

### 6.3 Sensitivities beside the base

*Table 5. Sensitivities beside the base, on the same draws (10,000-path grid unless stated).*

| Case | Zero capex | Guidance capex | 5% frontier, grid (UCB to LCB) | 10% frontier, grid |
|---|---|---|---|---|
| Base, $\beta$ = 0.75 | 0.29% (0.18 to 0.40%) | 52.70% (52.27 to 53.13%) | 4.5bn | 6.5bn |
| Phosphate 3 ramp on, $\beta$ = 0.50 | 0.00% (0.00 to 0.06%) | 34.97% (34.33 to 35.61%) | 9.5 to 10.0bn | 11.0 to 11.5bn |
| Phosphate 3 ramp on, $\beta$ = 0.75 | 0.25% (0.15 to 0.35%) | 45.85% (45.39 to 46.31%) | 5.0bn | 7.0 to 7.5bn |
| Phosphate 3 ramp on, $\beta$ = 1.00 | 5.36% (4.93 to 5.79%) | 52.36% (51.90 to 52.82%) | none (LCB 0) | 2.5 to 3.0bn |
| Note 46.1.3 case, 100,000 paths | 0.00% (0.00 to 0.006%) | 42.11% (41.95 to 42.27%) | 9.5bn | 11.0bn |
| Note 46.1.3 case, ramp on | 0.00% (0.00 to 0.06%) | 27.87% (27.18 to 28.56%) | 11.0 to 11.5bn | 12.5bn |
| H1 2026 re-anchor, $\beta$ = 0.75 | 0.78% (0.61 to 0.95%) | 49.34% (48.95 to 49.73%) | 4.0 to 4.5bn | 6.0 to 6.5bn |
| H1 2026 re-anchor, $\beta$ = 1.00 | 6.48% (6.01 to 6.95%) | 54.02% (53.55 to 54.49%) | none | 1.5 to 2.0bn |
| Annual-scale calibration, $\beta$ = 0.75 | 4.00% (3.62 to 4.38%) | 57.62% (57.11 to 58.13%) | 0 to 0.5bn | 2.5 to 3.0bn |
| Annual-scale correlation only, $\beta$ = 0.75 | 1.21% (1.00 to 1.42%) | 54.61% (54.20 to 55.02%) | 2.5 to 3.0bn | 4.5 to 5.0bn |
| Annual-scale volatility only, $\beta$ = 0.75 | 1.39% (1.16 to 1.62%) | 55.72% (55.21 to 56.23%) | 2.5bn | 4.5 to 5.0bn |
| 2026 spot-price start, $\beta$ = 0.50 | 0.00% (0.00 to 0.06%) | 20.92% (20.24 to 21.60%) | 11.5 to 12.0bn | 13.0 to 13.5bn |
| 2026 spot-price start, $\beta$ = 0.75 | 0.01% (0.00 to 0.03%) | 25.09% (24.40 to 25.78%) | 8.5 to 9.0bn | 11.0 to 11.5bn |
| 2026 spot-price start, $\beta$ = 1.00 | 0.63% (0.48 to 0.78%) | 27.57% (26.88 to 28.26%) | 5.5 to 6.0bn | 8.5 to 9.0bn |
| New capex earns 10% from year 3, $\beta$ = 0.50 | 0.00% (0.00 to 0.06%) | 19.26% (18.59 to 19.93%) | 11.5 to 12.0bn | 13.0 to 13.5bn |
| New capex earns 10% from year 3, $\beta$ = 0.75 | 0.29% (0.18 to 0.40%) | 35.73% (35.10 to 36.36%) | 5.5 to 6.0bn | 8.0 to 8.5bn |
| New capex earns 10% from year 3, $\beta$ = 1.00 | 5.22% (4.80 to 5.64%) | 45.18% (44.67 to 45.69%) | none (LCB 0) | 2.5 to 3.5bn |
| Segment EBITDA floored at zero, $\beta$ = 0.75 | 0.22% (0.13 to 0.31%) | 52.66% (52.23 to 53.09%) | 4.5 to 5.0bn | 6.5bn |
| Segment EBITDA floored at zero, $\beta$ = 1.00 | 3.22% (2.88 to 3.56%) | 56.26% (55.75 to 56.77%) | 0.5 to 1.0bn | 3.0bn |
| Fit window from 2000, $\beta$ = 0.75 | 0.94% (0.75 to 1.13%) | 55.08% (54.61 to 55.55%) | 3.0 to 3.5bn | 5.0 to 5.5bn |
| Fit window from 2000, $\beta$ = 1.00 | 8.96% (8.43 to 9.49%) | 58.66% (58.12 to 59.20%) | none | 0 to 0.5bn |
| Severance fee as a fixed charge, $\beta$ = 0.75 | 0.63% (0.48 to 0.78%) | n/a | 3.5 to 4.0bn | n/a |
| Severance fee as a fixed charge, $\beta$ = 1.00 | 6.72% (6.25 to 7.19%) | n/a | none | n/a |

The grid frontiers in this table use 10,000 paths on a 500m step, so they differ slightly from the 100,000-path frontiers in section 6.1. Every "none" at $\beta$ = 1.0 in this table has zero-capex breach between 5.2% and 9.0%; the floored-EBITDA row shows how much of that tail comes from segments earning negative EBITDA for years. The fit-window row fits volatility and correlation from 2000 instead of 2010 (aluminium 0.171, DAP 0.257, gold 0.129). The severance row treats the severance fee as a fixed annual charge at the FY2025 level instead of a share of income.

**Which inputs move the answer.** The 5% grid frontier at $\beta$ = 0.75 is 4.5bn in the base. Each change below is on the same draws, ranked by how far it moves that number:

*Table 6. Input changes ranked by how far they move the 5% grid frontier at pass-through 0.75.*

| Change from the base | 5% grid frontier, $\beta$ = 0.75 | Move |
|---|---|---|
| Annual-scale volatility and correlation | 0 to 0.5bn | -4.5bn |
| Pass-through 0.5 instead of 0.75 | 8.5 to 9.0bn | +4.0bn |
| Start from 2026 spot prices | 8.5 to 9.0bn | +4.0bn |
| Annual-scale correlation only | 2.5 to 3.0bn | -2.0bn |
| Annual-scale volatility only | 2.5bn | -2.0bn |
| Fit window from 2000 | 3.0 to 3.5bn | -1.5bn |
| New capex earns 10% from year 3 | 5.5 to 6.0bn | +1.0bn |
| Severance fee as a fixed charge | 3.5 to 4.0bn | -1.0bn |
| Threshold 2.5x instead of 3.0x | 3.5 to 4.0bn | -1.0bn |
| Phosphate 3 ramp on | 5.0bn | +0.5bn |
| Threshold 3.5x instead of 3.0x | 5.0 to 5.5bn | +0.5bn |
| H1 2026 re-anchor | 4.0 to 4.5bn | -0.5bn |
| Segment EBITDA floored at zero | 4.5 to 5.0bn | 0 |

Moves are measured on the UCB-based frontier, on a 500m grid, so a move of 0.5bn is one grid step. Pass-through is not the only input as large as any policy: the calibration time scale and the starting prices are as large.

**Leverage threshold.** The 3.0x ceiling is a management target, not a covenant, so the answer is shown across thresholds on the base paths. The 2.5x row is the second threshold of section 5.

*Table 7. Breach probability and 5% grid frontier across leverage thresholds.*

| Threshold | Zero capex, $\beta$ = 0.75 | Guidance capex, $\beta$ = 0.75 | 5% grid frontier, $\beta$ = 0.50 | $\beta$ = 0.75 | $\beta$ = 1.00 |
|---|---|---|---|---|---|
| 1.5x | 2.67% (2.36 to 2.98%) | 82.09% (81.43 to 82.75%) | 5.0 to 5.5bn | 1.0bn | none |
| 2.0x | 0.80% (0.63 to 0.97%) | 70.52% (69.84 to 71.20%) | 7.0bn | 3.0bn | none |
| 2.5x | 0.45% (0.32 to 0.58%) | 60.77% (60.19 to 61.35%) | 8.0bn | 3.5 to 4.0bn | none |
| 3.0x (base) | 0.29% (0.18 to 0.40%) | 52.70% (52.27 to 53.13%) | 8.5 to 9.0bn | 4.5bn | none (LCB 0) |
| 3.5x | 0.21% (0.12 to 0.30%) | 45.47% (45.03 to 45.91%) | 9.5 to 10.0bn | 5.0 to 5.5bn | none (LCB 0) |
| 4.0x | 0.20% (0.11 to 0.29%) | 39.30% (38.73 to 39.87%) | 10.5 to 11.0bn | 5.5 to 6.0bn | 0 to 0.5bn |

Guidance capex breaches every threshold up to 4.0x on more than a third of paths at $\beta$ = 0.75.

**2026 spot-price start (cuts against the headline).** The base starts every path at the FY2025 average prices, because FY2025 EBITDA is the audited anchor. Starting instead from the October 2026 prices, the last month in the snapshot (aluminium USD 3,061/t against a 2025 average of 2,632, DAP 803 against 685, gold 4,105 against 3,442), with segment EBITDA moved by pass-through times the revenue slope, cuts guidance-capex breach roughly in half at every pass-through and raises the 5% grid frontier by 3 to 4bn at 0.5 and 0.75, and from none to 5.5bn at 1.0. This lowers the breach probability, so it cuts against the headline. I keep FY2025 as the base because a starting point above the average is itself one draw of the price process, and the model has no drift to say whether prices stay there.

**New capex that earns.** In the base, capex adds debt but no EBITDA, which biases leverage up. In this case every riyal of capex earns a 10% EBITDA return from two years after it is spent (SAR 1.55bn a year by 2028 at guidance, 4.65bn by 2030). The 10% is an assumption, not a Ma'aden figure (decision 66). It cuts guidance-case breach by 11 to 27 points but leaves guidance above the 10% frontier at every pass-through.

**Phosphate 3 ramp.** In the base, capex adds debt but no EBITDA. The ramp switch adds output from the new phosphate plant starting in 2027, the one sourced fact, at an assumed 1,500 thousand tonnes of capacity reaching 90% by 2030, earning the FY2025 phosphate EBITDA per tonne. On the same draws it cuts guidance-case breach by 11.48 points (10.88 to 12.08) at $\beta$ = 0.5, 6.85 points (6.28 to 7.42) at 0.75 and 4.21 points (3.79 to 4.63) at 1.0 and raises the frontier by about 0.5 to 1bn. At $\beta$ = 1.0 it slightly raises zero-capex breach, because more tonnes mean more exposure to the DAP price.

**Note 46.1.3 case.** The company's own sensitivity note gives the profit effect of a 10% price move. Divided by 10% of FY2025 segment revenue it implies 0.92 for aluminium, 1.00 for gold and 0.17 for phosphate. The phosphate figure is about 17% of segment revenue and matches no disclosed revenue, volume or receivables line, so the likeliest reading is that it covers only provisionally priced sales. I therefore read this case as a lower bound on phosphate exposure, not as evidence that costs absorb DAP moves, and it is not the base (decision 58).

**H1 2026 re-anchor.** Starting from the 30 June 2026 interim balance sheet gives leverage of 1.38x on LTM EBITDA. It raises zero-capex breach but lowers guidance-case breach, because the first model step covers only the second half of 2026 and so spends half a year less capex.

### 6.4 Deferral works, collars and swaps barely move the needle

*Table 8. Paired change in breach probability for each policy and outage case against no policy.*

| Change in P(max L > 3.0x) against no policy, paired (95% CI) | $\beta$ = 0.50 | $\beta$ = 0.75 | $\beta$ = 1.00 |
|---|---|---|---|
| Defer 50% of capex above 2.0x (16bn) | -19.97 pts (-20.71 to -19.23) | -9.73 pts (-10.36 to -9.10) | -5.27 pts (-5.75 to -4.79) |
| 75% aluminium collar (15.5bn) | -0.29 pts (-0.58 to +0.00) | -0.30 pts (-0.56 to -0.04) | -0.37 pts (-0.57 to -0.17) |
| 50% pay-fixed swap (16bn) | +0.08 pts (-0.08 to +0.24) | +0.04 pts (-0.10 to +0.18) | +0.04 pts (-0.06 to +0.14) |
| Outages at the history rate, 0.067 a year, 12-month mean, 50% volume haircut (16bn) | +10.28 pts (+9.71 to +10.85) | +7.34 pts (+6.84 to +7.84) | +5.23 pts (+4.80 to +5.66) |
| Stress scenario: outages 0.5 a year, 12-month mean, 50% volume haircut (16bn) | +41.24 pts (+40.62 to +41.86) | +32.84 pts (+32.15 to +33.53) | +25.99 pts (+25.28 to +26.70) |

In the 100,000-path frontier search, the policies move the 5% frontier as follows (UCB rule, no policy first):

*Table 9. 5% frontier by policy, monthly and annual-scale calibration (100,000 paths).*

| 5% frontier, SAR bn a year (UCB to LCB) | $\beta$ = 0.50, monthly | $\beta$ = 0.50, annual-scale | $\beta$ = 0.75, monthly | $\beta$ = 0.75, annual-scale | $\beta$ = 1.00, monthly | Note 46.1.3 case |
|---|---|---|---|---|---|---|
| No policy | 9.2 to 9.3 | 6.8 to 6.9 | 4.9 to 5.1 | 0.9 to 1.0 | none (LCB 0.1) | 9.9 to 10.0 |
| 75% aluminium collar | 9.5 | 7.3 to 7.4 | 5.3 to 5.4 | 1.7 to 1.8 | 0.5 to 0.7 | 10.2 to 10.3 |
| 75% collar and defer 50% above 2.0x | 11.0 to 11.1 | 8.5 to 8.6 | 5.8 to 5.9 | 1.8 to 2.0 | 0.5 to 0.7 | 12.1 to 12.2 |

At $\beta$ = 1.0 with the annual-scale calibration no policy reaches the 5% limit at any capex. The best policy adds at most about 2bn to the frontier, while moving pass-through from 1.0 to 0.5 adds about 9bn.

**Ranking and selection at guidance capex.** I compared all 18 configurations at SAR 15.5bn a year, where deferral triggers on many paths and the policies produce different outcomes. Breach indicators are grouped into 500 batch means of 100 antithetic pairs each, so the batch means are close to normal and independent; subset selection used all 500 batches, and Kim-Nelson started from $n_0$ = 20 batches and, with gaps this large, finished at that first stage. The indifference zone is 1 point of breach probability. At $\beta$ = 0.75 one point equals about SAR 0.19bn a year of capex on the no-policy curve, less than half the grid step, so a smaller gap is not a difference a lender would act on (0.13bn at 0.5 and 0.27bn at 1.0). Subset selection keeps the 75% collar with 50% deferral above 2.0x, with and without the swap, at 0.75, 1.0 and in the filing case, and adds the 50% collar versions at 0.5. Kim-Nelson then picks one of that pair; the two differ by at most 0.04 points, well inside the indifference zone, so the swap makes no practical difference. Against no policy the collar with 50% deferral, without the swap, changes guidance-capex breach by -20.92 points (-21.14 to -20.70) at $\beta$ = 0.5, -10.83 (-11.03 to -10.62) at 0.75 and -6.17 (-6.34 to -6.01) at 1.0. Most of that is deferral: the collar alone gives -0.31, -0.30 and -0.42 points. Selection ranks on breach probability only. Under zero drift the zero-cost collar's expected payoff is close to nil (its mean cost in the simulation is within SAR 0.1m a year of zero), so hedges are close to free and cost is not ranked; deferral's cost, the EBITDA it gives up, is reported separately below.

Deferral is not free. At 16bn and $\beta$ = 1.0 it gives up SAR 163m (161 to 165) of EBITDA a year and leaves a mean deferred backlog of SAR 12.6bn at 2030. Collars help little because they cover only aluminium, while DAP drives most of the downside. An arithmetic-average (Asian) collar, priced with the geometric control variate of section 5, does slightly worse than the standard collar: at guidance capex and $\beta$ = 1.0 it changes breach by -0.13 points (-0.24 to -0.02) against no hedge, 0.24 points (0.06 to 0.42) less protection than the standard collar, consistent with averaging damping the payoff when prices fall fast.

**Outages.** At the frequency the cited history supports, a year-long outage that halves export volumes adds 5 to 10 points to breach at 16bn. That is material, more than any hedge. The once-every-two-years row is a stress scenario; history does not support that frequency, since 0.5 a year is well above the upper end of the Poisson interval for the historical rate (0.014 to 0.195). In the actual 2026 episode group EBITDA still rose because DAP prices rose, which the model's fixed-volume price paths do not capture.

### 6.5 Model risk

At zero capex and $\beta$ = 1.0, breach probability is 5.22% under GBM but 0.93% (0.74 to 1.12%) under the mean-reverting model with the Kendall bias-corrected fit, which is the OU estimate I rely on. The raw fit gives 0.32% (0.21 to 0.43%); in short samples the raw AR(1) coefficient overstates how fast prices revert, so it removes too much of the tail. At guidance capex the corrected OU model is below GBM at every pass-through, by 9.84 points (9.26 to 10.42) at 0.5, 7.92 (7.32 to 8.52) at 0.75 and 6.37 (5.81 to 6.93) at 1.0. With the raw fit the sign of the difference flips across pass-through, from -2.96 points at 0.5 to +4.80 at 1.0; that flip comes from the uncorrected fit. In the rolling backtest the GBM 5th to 95th percentile bands covered realized prices less often than the 90% they claim: aluminium 83% (72 to 94%), DAP 77% (65 to 89%), gold 68% (55 to 81%). The price model is, if anything, too calm. The annual-scale calibration in section 6.1 is one reason: monthly changes understate how far, and how jointly, prices move over a year. Fat tails in DAP returns, which the lognormal shocks do not have, are another.

### 6.6 Reading many intervals together

Each interval in this report is a marginal 95% interval. When many are read together, the chance that at least one misses is larger than 5% (Lecture 13, slide 28; Lecture 14, slide 10). The report reads three families of intervals, and each needs a different answer.

- **The frontier search over the capex grid needs no correction.** Higher capex never lowers leverage on any path, so estimated breach rises with capex, and so does its upper bound wherever breach is between the first breaching path and 50% (both are checked by tests). A frontier that is too high therefore needs one interval, at the first capex that truly breaches the limit, to fall below it. That has probability at most 2.5%, however many grid points are searched.
- **The policy table in section 6.4 is corrected with Bonferroni.** Its 15 paired differences are each tight because they are paired on common random numbers, but pairing does not make 15 intervals hold at once. With 95% joint confidence each interval widens from 1.96 to 2.94 standard errors. Every conclusion survives except the collar at $\beta$ = 0.75, whose interval becomes -0.68 to +0.08 points and now includes zero; at 0.5 it already did. Deferral (-21.08 to -18.86 points at 0.5, -10.67 to -8.79 at 0.75, -5.99 to -4.55 at 1.0) and both outage rows stay clearly non-zero, and the swap stays indistinguishable from zero. The collar at 1.0 stays significant but small (-0.67 to -0.07). So the jointly valid reading is that deferral matters, outages matter, and neither the collar nor the swap reliably does.
- **The named-capex table in section 6.2 is corrected with Bonferroni.** For its 12 breach levels each interval widens to 2.87 standard errors; the widest joint half-width is about 1 point, which changes no comparison drawn from that table.

The selection procedure of section 6.4 controls its own error rate across all 18 configurations, so its result needs no further correction.

## 7. Are the results reasonable?

- **Direction.** Breach rises with capex on every curve and with pass-through at low capex, on common draws, and tests check both orderings.
- **Deterministic anchor.** At zero volatility the simulation reproduces the deterministic waterfall, and the reverse stress test at zero capex matches the bisection breakeven. With EBITDA flat, 2030 leverage at guidance capex is 2.45x, below 3.0x, so the breaches come from price paths, as they should.
- **Scale of the tail.** At $\beta$ = 1.0, 2.46% (2.16 to 2.76%) of paths end 2030 with EBITDA at or below zero, and the 2030 EBITDA 5th percentile is SAR 2,016m against SAR 16,159m in FY2025. A diversified miner earning nothing for a year is extreme, which is why I label 1.0 a stress. At 0.5 the 5th percentile is SAR 9,087m and no path goes below zero.
- **Crossing curves.** At very high capex, lower pass-through is slightly worse, because it also damps the price upside that rescues some paths. That is a real feature of the linear model, not a bug.
- **Against the company's own numbers.** The model's +100bp cost is SAR 228.85m a year on year-end floating debt. The company's figure is SAR 333.83m, more than 1% of all principal, so no year-end balance reproduces it and the note gives no basis. I report both rather than reconcile them.
- **What is missing.** Segment EBITDA is linear in price with no curtailment or cost floor, so at $\beta$ = 1.0 phosphate EBITDA turns negative after the DAP price roughly halves. That inflates the $\beta$ = 1.0 tail: flooring each segment's EBITDA at zero cuts zero-capex breach from 5.22% to 3.22% (2.88 to 3.56%) and moves the 5% grid frontier from none to 0.5 to 1.0bn.

## 8. Software packages, alternatives and trade-offs

The model is plain Python 3.13: NumPy for the simulation arrays, SciPy for distributions, root finding and statistical tests, pandas for inputs and tables, statsmodels for regressions, ADF tests and Newey-West errors, matplotlib for figures, openpyxl for the formula-live Excel model, python-pptx for the slide deck and pytest for 200-plus tests. Versions are pinned in `requirements.txt`. Random numbers come from NumPy's `default_rng`, which is the PCG64 generator, seeded with 42. `src/draws.py` draws half the standard normals and appends their negatives to form antithetic pairs, and every capex level, policy and sensitivity reuses that one array. Runs that need their own stream, such as the importance-sampling pilot, its main run and the crude comparison, use `default_rng([seed, k])` with a different k for each. NumPy passes the seed and k through its SeedSequence, so the streams do not overlap. NumPy holds the shocks as one array of paths by years by commodities. The waterfall steps through the five years, but each step is one vectorized operation over every path, so a capex level costs one pass over the array. SciPy supplies the normal and chi-square quantiles behind every interval, and `brentq`, a bracketing root finder, solves the zero-cost collar's call strike; the capex breakevens use the project's own bisection. statsmodels fits the regressions with Newey-West errors, runs the ADF unit-root tests, and runs the Lilliefors test, which corrects the Kolmogorov-Smirnov critical values for parameters estimated from the same data.

*Table 10. Software and modeling choices, the alternatives and the reasons.*

| Choice | Alternative | Why this one |
|---|---|---|
| Python and NumPy, vectorized over paths | Excel with @RISK, or Arena or Simio | Every policy and sensitivity needs the same pre-drawn shocks; arrays make common random numbers trivial and the run reproducible from one command. The Excel model is kept for the deterministic core so a reader can audit it |
| Annual steps | Monthly with a quarterly LTM test (built in v0.1) | The leverage target is annual; monthly paths added noise, not decisions |
| GBM with zero drift | OU on real prices | Unit-root tests do not reject GBM for DAP and gold; OU is run beside it as model risk |
| Pass-through axis | One estimated value | Six quarters cannot estimate it |
| SOFR Vasicek | SAIBOR series | No SAIBOR history was available; the peg ties the two |
| UCB frontier | Point-estimate frontier | The point estimate flips feasibility with the seed at the edge |
| Kim-Nelson plus subset selection | Pick the best point estimate | Controls the chance of picking a worse policy within a 1-point indifference zone |
| Documents generated from the results file | Typed numbers | A rebuild cannot leave a stale number behind; tests check every cited key |

The cost of this approach is speed of iteration. The full rerun with two 1,000,000-path checks and the policy search at four pass-through cases takes far longer than a spreadsheet recalculation, so I cache the heavy items and rerun them only with `--full`.

## 9. Challenges

**(a) An estimate sitting on the limit.** With costs fixed, zero-capex breach came out at almost exactly 5%. At 10,000 paths that made feasibility flip with the seed: one draw said zero capex was allowed, another said it was not. That is not a numerical accident. When the true probability is on the limit, a point estimate is above it about half the time. I changed the rule so that a capex level is feasible only if the 95% upper confidence bound on its breach probability is at or below the limit, and I ran two independent 1,000,000-path runs to confirm that the true value is on the edge. The same episode showed that the 5% came from one assumption, fixed phosphate costs, which led me to treat pass-through as an axis. I first tried to estimate pass-through by regressing quarterly segment EBITDA on price times volume, but regression could not identify it. The phosphate estimate was 1.52 with a 95% interval from -2.13 to 5.17.

**(b) A derived input that was wrong.** I first derived the floating share of debt as 82.6%, one minus the sukuk over total principal, on the reasoning that everything except the sukuk floats. A post-build review of Note 46.1.2 showed fixed-rate borrowings of SAR 9,643.64m, which include the SIDF loans as well as the sukuk, so the floating share is 70.4%. The model's +100bp cost is now SAR 228.85m a year. The inputs I spot-checked against the filings all matched. The lesson is that checking copied values does not catch an error in a derived quantity, because the derivation, not the copy, carried the mistake.

**(c) Importance sampling that failed.** I used one-step cross-entropy importance sampling (a mean shift fitted on a 20,000-path pilot, then 200,000 paths) to tighten rare breach probabilities. Each estimate is checked on two diagnostics: the effective sample size, $(\sum w)^2 / \sum w^2$, must be at least 1,000, and the mean likelihood-ratio weight must be within its confidence interval of 1. At $\beta$ = 1.0 it works: at zero capex it gives 5.08% (5.04 to 5.12%) against crude 5.09% (4.99 to 5.18%), with an effective sample size of 5,243 and mean weight 1.001, a variance reduction of 5.6. At $\beta$ = 0.5 it fails. The pilot saw no breaches, so the shift was fitted to the most extreme paths that did not breach and points in no useful direction. The effective sample size is 11 and the mean weight is 0.03 instead of 1, so a handful of paths carry all the weight and the variance reduction factors it printed, up to 64,000, mean nothing. At $\beta$ = 0.75 and capex up to 2bn the effective sample size is 287 to 753, below the bar. The submitted draft reported that importance sampling cut the standard error of the zero-capex breach probability by 4.5 times at $\beta$ = 0.75 and 2.4 times at 1.0. The 1.0 figure holds (2.37, with both diagnostics passed). The 0.75 figure does not: its effective sample size is 287, below the bar, so that 4.5 should not be relied on. Where importance sampling fails, the report relies on crude Monte Carlo: at $\beta$ = 0.5 and zero capex no breach in 200,000 antithetic paths, so the rule-of-three bound over 100,000 pairs puts the probability below 0.003%. Every breach probability in the results tables is a crude estimate.

**(d) Other problems.** Selection first ran at zero capex, where deferral never triggers and the collar is free, so its "three best configurations" were identical policies; it now runs at guidance capex (section 6.4). Zero-hit estimates first printed a [0, 0] interval, which claims certainty; they now carry the rule-of-three bound over pairs. Several pages of the integrated report have no text layer, so they were rendered and read as images.

## 10. What I learned

- **One unobserved assumption outweighed every policy.** Pass-through moved zero-capex breach from 0.00% to 5.22%, while the best collar moved it by less than half a point. If I had picked one value and moved on, every policy ranking in this report would have rested on it.
- **Variance reduction depends on where you measure it.** Antithetic pairs cut variance by a factor of 3.7 (3.6 to 3.8) at guidance capex but only 1.06 (1.04 to 1.07) in the zero-capex tail, where breach depends on the joint extreme rather than a symmetric shock. Common random numbers did far more for comparisons than antithetics did for levels.
- **Confidence intervals are easy to get wrong.** With antithetic pairs the two paths in a pair are dependent, so treating 10,000 paths as 10,000 independent draws understates the error. A proportion with zero hits does not have a zero-width interval. I fixed both after an audit found them.
- **The choice of price model is itself a result.** GBM and the bias-corrected mean-reverting model disagree by about 4 points at zero capex and 6 to 10 points at guidance. I now report the gap rather than pick a winner.
- **The time scale of the calibration matters.** The same 2010 to 2026 prices give an aluminium-DAP correlation of 0.09 from monthly changes and 0.67 from 12-month changes, and the annual-scale estimates move the frontier at 0.75 from 4.9bn to 0.9bn. A model tested annually should be checked against annual-scale estimates.

## 11. Next steps

If I started again, I would change the order of work:

1. Verify inputs against the filings before writing code, including every derived quantity, not only copied values.
2. Start with the deterministic waterfall and agree its outputs with the company's reported metrics before adding randomness.
3. Link capex to EBITDA from the first version. Capex that adds debt but no earnings biases leverage up, and fixing it late changed the frontier.
4. Prefer disclosed figures over derived ones whenever the filing gives both.

The model itself needs:

5. A time-varying liquidity cap. The SAR 11.25bn revolving facility matures in December 2027, and the model assumes it is renewed.
6. A decision on the severance fee basis, which is currently income-based with a fixed-charge sensitivity.
7. Confirmation of the credit rating from Moody's directly; the current source is a news report.
8. The cost-of-sales split (sulphur, ammonia, alumina, power) to replace the pass-through axis with an estimate per segment, and the Phosphate 3 capacity and ramp from a project schedule.

## 12. Fit to INDENG 174 and IEOR

*Table 11. Model components and the course material they draw on.*

| Model component | Course material |
|---|---|
| Input modeling procedure: physics first, fit, tests and graphs, empirical fallback | Lecture 11, slide 17 |
| GBM's physical basis: prices move by compounded multiplicative shocks, so they stay positive | Lecture 11, slide 24 |
| Input modeling without data: outage rate from three historical events, plus a stress scenario | Lecture 12, slides 14 and 17 |
| Dependence as an input; monthly versus annual correlation | Lecture 12, slide 21 |
| Sample size and accuracy statements | Lecture 10, slide 22; Lecture 11, slide 6 |
| Sensitivity and model risk | Lecture 12, slide 25; Lecture 13, slide 20 |
| CI for the difference, not overlapping CIs; joint confidence | Lecture 13, slide 28; Lecture 14, slide 10 |
| Many systems; subset selection | Lecture 13, slide 29; Lecture 14, slide 14 |
| Statistical versus practical significance (1-point indifference zone) | Lecture 14; Lecture 15, slide 2 |
| Ranking and selection (Kim-Nelson, indifference zone) | Lecture 15, slides 10 and 13 |
| Sample average approximation and its validation | Lecture 16, slide 22; Lecture 17, slides 16 to 18 |
| Antithetic variates, control variates, importance sampling | IEOR 221 Module 10, pp. 9 to 11 |

For IEOR more broadly, the project is a decision under uncertainty with a stochastic constraint. The decision variable is capex, the constraint is a breach probability that can only be estimated, and the policies are recourse actions that relax the constraint at a cost. The answer a lender can use is a frontier with its sampling uncertainty attached.

## Appendix A. Sources

- Ma'aden, Integrated Report 2025, including the audited consolidated financial statements, Notes 35, 46 and 47.
- Ma'aden condensed consolidated interim financial statements for the six months to 30 June 2026.
- Ma'aden results releases: Q3 2025, FY2025, Q1 2026 and Q2 2026.
- World Bank Commodity Price Data (Pink Sheet), monthly.
- US CPI (FRED CPIAUCSL) and SOFR (FRED).
- Course materials: INDENG 174 Lectures 10 to 17 (slide numbers in section 12); IEOR 221 Module 10.
- Download links, retrieval dates and SHA-256 hashes for each filing: `source/README.md`.

Page-level citations for every input are in `inputs/assumptions.csv`, and the line-by-line check is in `docs/input_verification.md`.

## Appendix B. How to run the code

The full instructions are in `HOW_TO_RUN.md`. In short:

Windows (PowerShell or Git Bash):

```
git clone https://github.com/salmankoshy/maaden.git
cd maaden
git switch final
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pytest -q
.venv/Scripts/python scripts/run_all.py
```

macOS or Linux:

```
git clone https://github.com/salmankoshy/maaden.git
cd maaden
git switch final
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python scripts/run_all.py
```

`run_all.py` rebuilds every result, table and figure from committed inputs with seed 42 and never downloads data. `run_all.py --full` also recomputes the heavy overnight items.

## Appendix C. AI assistance

AI wrote the code and drafted text. I used Anthropic's Claude, through Claude Code for the code, tests and document drafts and through claude.ai for review and for reading figures from the filings. I chose the question and made the modeling decisions, which are logged with reasons in `docs/decisions.md`. The full AI transcripts are attached to the Gradescope submission; they are not in this repository.
