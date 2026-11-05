# Tier 2 report: stochastic credit core

Branch `credit-core`. Not tagged, not pushed. All SAR m unless stated.

## Commits and tests

- f519793: `src/credit_mc.py`, tests, figures, results, README subsection, decisions section 23. All the Tier 2 work went into one commit.
- 46 passed, 0 failed (`.venv/Scripts/python.exe -m pytest`).
- Each test you listed is in `tests/test_credit_mc.py`:
  - sigma = 0 reproduces the Tier 1 L path exactly (array equality)
  - simulated correlation within 0.03 of input at 100k
  - antithetic rows are exact negatives
  - P(breach) is non-decreasing in capex
  - pair-mean CI is narrower than iid CI
- I added three more: the CI formula, EBITDA <= 0 counting as a breach, and the EBITDA formula by hand.

## Headline

10,000 antithetic paths, seed 42. 95% CI from pair means. Breakeven is the flat-EBITDA Tier 1 value for that threshold.

| Capex (SAR m a year) | Threshold | P(L_2030 > x) | P(max L > x) |
|---|---|---|---|
| 2026 guidance, 15,500 | 2.5x | 56.1% [55.6, 56.6] | 62.9% [62.2, 63.5] |
| Tier 1 breakeven, 15,639 | 2.5x | 56.6% [56.1, 57.1] | 63.3% [62.6, 63.9] |
| 2026 guidance, 15,500 | 3.0x | 51.0% [50.6, 51.3] | 56.6% [56.1, 57.1] |
| Tier 1 breakeven, 17,113 | 3.0x | 56.7% [56.2, 57.2] | 62.3% [61.7, 62.9] |

**Do not present these as real-world breach odds yet.** The CIs are narrow, but they measure sampling error only, not model error. The level comes mostly from the assumptions:

- **EBITDA range:** simulated 2030 EBITDA runs from 2,016 (5th percentile) to 36,862 (95th), against FY25's 16,159. FY25 EBITDA is not known to have varied like this.
- **DAP dominates:** first-order one-year EBITDA standard deviation is 4,120 from DAP, 1,604 from aluminium and 777 from gold. With no phosphate input-cost pass-through, DAP moves EBITDA one-for-one.
- **No mean reversion:** shocks are permanent and costs never adjust, so the spread widens every year. 2.46% of paths reach EBITDA <= 0 in at least one year.
- **Why about 57%, not 50%, at the breakeven:** zero drift in price means the median price falls (log drift is -sigma^2/2), so median 2030 EBITDA is 14,116, not 16,159. Leverage also rises faster as EBITDA falls than it declines as EBITDA rises.

The relative results are more reliable than the levels: the slope against capex and the comparison between thresholds. From 10bn to 22bn of capex, P(max L > 3.0x) goes from 34.4% to 76.3%.

## Outputs

- `results/credit.json`, key `stochastic`
- `results/tables/credit_mc_capex_grid.csv` (25 capex levels, both thresholds, both measures)
- `results/tables/credit_mc_breach_curve.csv` and `credit_mc_headline.csv`
- `results/figures/credit_mc_breach_vs_capex.png`
- `results/figures/credit_mc_breach_curve.png`, an extra figure for the breach curve, labeled "capex held at 2026 guidance (assumption)"

## All assumptions

Reasons are in `docs/decisions.md` section 23.

1. Zero-drift GBM (E[P_t] = P_0), annual steps, 2026-2030.
2. Sigma from monthly log returns, 2010-01 to 2026-10 (201 returns), times sqrt(12): aluminium 0.159, DAP 0.235, gold 0.123.
3. Correlation from the same monthly window, applied to annual shocks: Al-DAP 0.088, Al-gold 0.240, DAP-gold 0.140.
4. Segment EBITDA = FY25 + Q x FX x b x (P - P_0) / scaling. Q is FY25 production, b is FY25 realized / Pink Sheet average, P_0 is the Pink Sheet FY25 average.
5. Costs fixed. Corporate gap fixed at 1,440 (derived row). Gold is the only price driver for BMNM.
6. Tier 1 waterfall unchanged: refinancing assumed, cash constant, no new-capacity EBITDA, capex flat.
7. No floor on EBITDA; EBITDA <= 0 is a breach. Debt can go negative and earn interest.
8. No PLACEHOLDER row is read.

## What to verify

- **Start point.** P_0 is the FY25 average per your spec, but anchor prices (Oct-26: Al 3,061, DAP 803, gold 4,105) are well above it (2,632, 685, 3,442). Starting from today's prices would lower the probabilities. The model doesn't quantify this.
- **Aluminium Q.** FY25 production of 999 kmt exceeds primary sales of 593 kmt (FRP 309 sold separately), so the aluminium sensitivity may be high.
- **Annual step used as an annual average.** Correction from Tier 3: this line originally said the step overstates volatility and is the largest simple correction. The diagnostics show the opposite for sigma: monthly x sqrt(12) is below 12-month volatility for all three commodities (`docs/decisions.md` section 25).
- **Monthly correlation applied to annual shocks.** Not tested.
- **`corporate_ebitda` FY25** is a derived row (segments minus group), not a reported line.
- **Input-to-filing checks** are not repeated here; see the Tier 1 report.
