# Modeling decisions

## 1. Drift convention (v0.1 zero; v0.2 $\mu=\pi$; historical as sensitivity)

v0.1 uses zero drift (mu = 0, so E[S_t] = S_0): a 12-month credit view should not extrapolate 16 years of aluminium price history. The fitted historical drift is reported in results.json (`mu_hat`); `drift_mode = historical` in assumptions.csv switches it on as a sensitivity. Sigma is the annualized sample volatility of monthly log returns, 2010-01 to the anchor month.

## 2. Real vs nominal (fit real, re-inflate at $\pi$)

The credit core is nominal: GBM is fitted to nominal Pink Sheet prices with zero drift, and costs, the corporate gap and the interest rate are flat nominal. The OU alternative (section 32) is fitted to CPI-deflated prices and simulated in FY25 money. It is not re-inflated, because `pi_expected_inflation` is a PLACEHOLDER and is not read. Real prices against flat costs are consistent in FY25 terms; flat nominal debt against real EBITDA slightly overstates leverage if inflation is positive. The planned "fit real, re-inflate at pi" step waits on a sourced inflation input.

## 3. Margin model (unit-cost anchor vs linear regression; back-test)

EBITDA_Al = (b P - c) Q FX, P = Pink Sheet aluminium price. b = realized price / Pink Sheet average over H1-26 (production-weighted realized price); c = b Pbar - EBITDA/(Q FX), Q = H1-26 production. This makes the model reproduce H1-26 EBITDA exactly (test f). Q = production in every period, including the back-test, because FRP is sold separately (FY25: 309 kmt FRP alongside 593 kmt primary sales) and 2026 sales volumes are not disclosed, so production is the only volume measure consistent across periods. c is therefore per tonne produced. Back-test (Q3-25, Q4-25, FY24, FY25, period-average Pink prices, b and c held at H1-26 values) under-predicts actual Al EBITDA by 30-54%: see results.json `backtest`. The H1-26 anchor does not extrapolate to earlier periods, so the unit cost c is not stable; treat model EBITDA levels as anchored to H1-26 only.

## 4. Group aggregation in v0.1 (fixed vs scaled bounds)

Scaling Al alone to group overstates group volatility, and holding everything else fixed understates it. v0.1 reports both. fixed: non-Al LTM held at its actual value to Q2-26 (phosphate + bmnm - corporate = 11,500 SAR m), so group LTM = Al LTM + 11,500 (lower bound on volatility). scaled: group LTM = Al LTM / Al share of group LTM (0.2996), perfect co-movement (upper bound).

## 5. LTM construction from half-year data

Quarterly data exists, so LTM is built from quarters. Before the simulation start (Q3-25..Q2-26), actual quarterly Al EBITDA is spread evenly over the three months of each quarter. Jul-Sep 2026 is not yet reported: the unit-cost model is applied to actual Pink Sheet prices for those months.

Implementation (v0.1): the 12-month history ends at the anchor month (Oct-26). Nov-25..Dec-25 = Q4-25 EBITDA / 3 per month; Jan-Jun 2026 = Q1-26 and Q2-26 / 3; Jul-Oct 2026 (not yet reported) = unit-cost model on actual Pink Sheet prices (Oct-26 included because its price is observed). Simulated months 1..12 are Nov-26..Oct-27; covenant tests at months 3, 6, 9, 12.

## 6. Gross vs net debt; lease treatment

Net debt anchor = 31-Dec-25 audited balance sheet, excluding leases (company definition): borrowings 32,429.42 less cash and equivalents 10,583.55 less time deposits 219.42 = 21,626.45 SAR m. Over FY25 EBITDA 16,159 this is 1.338x, reconciling to the reported 1.3x. Including leases (1,414.85) gives 1.426x; leases are a sensitivity. The H1-26 balance sheet is pending, so the anchor is two quarters stale.

## 7. Breach thresholds and test frequency

Company target range is 2-3x ND/EBITDA (Q1-26 release p1). Covenant levels are not disclosed (FY25 audited FS Note 35.13: covenants exist, in compliance at 31-Dec-25). The working thresholds 2.5x and 3.0x are analyst assumptions, inside and at the top of the target range, and will be reviewed in Phase 2. Test frequency defaults to 3 months.

## 8. Corporate cost treatment

corporate_ebitda is DERIVED, not sourced: sum of Al, phosphate and bmnm segment EBITDA minus group EBITDA, per period (positive = corporate cost / eliminations; Q1-26 group converted from USD at 3.75). Used via its Q3-25..Q2-26 LTM (1,714 SAR m) in `fixed` mode. Checked: non-Al LTM + Al LTM = group LTM exactly.

## 9. OU vs GBM per series (ADF result, half-life CI)

See sections 25 (nominal) and 32 (real). On real prices ADF rejects a unit root for aluminium, is borderline for DAP and does not reject for gold; bootstrap half-life CIs are wide (`overnight.q5_ou.half_life_bootstrap_months_kendall`). Gold keeps GBM in both specs. No single model is chosen: both are reported side by side, because the backtest (section 33) does not separate them clearly and the choice moves breach probabilities by more than any policy does.

## 10. Correlation on residuals; fit window; 2020-22 stress

GBM correlation comes from monthly log returns; OU correlation comes from AR(1) residuals, so the shocks of each model are correlated as fitted. Fit window: 2010-01 to the anchor month for both (the OU real series ends 2026-09 with the last CPI). The 2020-22 stress is the Q6 fixed-origin fan fitted only on data to 2019-12 (`overnight.q6_backtest.fit_on_pre_2020`); DAP stayed inside its GBM band in a small share of months, which is the clearest sign that the fitted volatility understates stress periods.

## 11. Capex ladders: attributable share, volume linkage, online lag

Not built. The credit core uses a flat annual capex grid with no project schedule, no attributable share for joint ventures, and no EBITDA from new capacity, so every result is a function of flat capex. A capex ladder needs a project-level schedule (amount, Ma'aden share, start year, ramp) that is NOT_FILLED; source: Ma'aden investor presentations and Integrated Report 2025 project pages (Salman). The deferral item (section 36) is the only place capex timing moves.

## 12. Waterfall: $\phi$, $C_{\min}$, refinancing

phi, the floating share, is 1 - fixed_rate_share = sukuk over principal (input row), used by the +100 bp shock (section 21) and the Vasicek item (section 38). C_min, a minimum cash balance, is not modeled: cash and time deposits are held at the 31-Dec-25 level, and every deficit is borrowed. All maturities are refinanced at the same all-in rate; the funding-gap test (section 24) is the check on whether that is plausible against the liquidity stock.

## 13. Tax: effective rate definition (zakat + tax over profit before zakat and tax)

tau_eff = (zakat - income tax credit + severance fee) / profit before zakat and tax, FY25, from the inputs row `tau_eff`. It is applied to max(EBITDA - D&A - interest, 0): no loss carry-forward and no deferred tax. Including the severance fee (a mining levy) roughly sextuples the rate against the ex-severance figure in the row's note. Because the severance fee is not strictly a profit tax, applying it to profit is an approximation; Salman should confirm whether to keep it in tau or move it into costs.

## 14. Natural hedge: market-linked vs administered input costs

Not built. Costs are fixed in every model, so a fall in product prices reaches EBITDA in full, with no offset from cheaper inputs (gas, sulphur, ammonia, alumina, power). That is the main structural reason the zero-capex breach probability is near 5% (section 39). Splitting costs into market-linked and administered parts needs cost-line data and input price series that are NOT_FILLED (Integrated Report 2025 segment cost notes; Pink Sheet sulphur and natural gas).

## 15. Disruption scenario parameters and sources

See section 37. Rates {0, 0.1, 0.25, 0.5} a year, mean durations {1, 3, 6} months and haircuts {25, 50%} form an analyst scenario grid, not a calibrated frequency. Historical event citations TODO (Salman); candidate events to check, not verified here: Red Sea shipping disruption and any disclosed plant or port outages.

## 16. Collar strike reference (model-implied forward, zero cost)

See section 34. There is no forward curve in the inputs, so F is the price at each roll: the October 2026 spot for quoted strike levels, and in simulation the previous model year's price with the FY25 average at the first roll. Zero cost is enforced by solving the call strike; because the strike ratio does not depend on F, the collar is zero-cost at every roll. A model-implied forward under zero drift equals spot, so the two references coincide in this model.

## 17. Deferral cost definition

See section 36. Cost = EBITDA forgone, ROIC x backlog lagged two years, with ROIC on an analyst grid {0, 5, 10, 15%}. The policy search (section 39) holds ROIC at 10%. Lower debt from deferring is not counted as a saving, and backlog unspent at 2030 is reported but not charged, which flatters deferral; both are stated with each result.

## 18. Antithetic CI method; multiplicity correction

Antithetic pairs (Z, -Z): p-hat is the mean of pair means, CI from the sample std of pair means over n/2 pairs, normal approximation (95%). With zero hits the CI is replaced by the rule-of-three bound p < 3/n. No multiplicity correction in v0.1 (two thresholds, reported separately).

## 19. Data gaps

- Phosphate rock 2023-11: missing in the earlier (2025) Pink Sheet release. Left as NaN, not repaired. Series is not a model driver.
- Update (2026 release, retrieved 2026-11-04): the source now reports 347.5 for 2023-11 (same as 2023-10). Value is the World Bank's, not ours; no NaNs remain since 2010-01 in any column. Fetch script keeps NaN as NaN if a gap reappears.

## Input notes (Phase 1a)

- Q2-26 group EBITDA is the rounded headline "SAR 3.9bn" (3,900); the exact figure is not in the release.
- Q1-26 group EBITDA is reported only in USD (964 USD m); converted at the 3.75 peg to 3,615 SAR m in checks. The stored value stays 964 USD m.
- Al volume Q = primary aluminium production, because 2026 sales volumes are not disclosed. For FY25 production (999 kmt) exceeds primary sales (593 kmt; FRP 309 kmt sold separately), so EBITDA per tonne is understated in annual periods; segments.csv uses production in every period for consistency.
- Q2-25 realized price conflict: 2,600 USD/t in the Q2-26 release vs 2,701 in the Q3-25 release (p4). Stored 2,600 (the later release); not used in H1-26 calibration, only in back-tests.
- segments.csv column `segment` uses `aluminum`, `phosphate`, `bmnm` (renamed Gold and Growth Minerals in Q2-26).
- Extract columns `source_url` and `note` are carried into assumptions.csv as extra trailing columns.
- Source PDFs: 3 of 5 downloaded to `source/` (Q2-26 release, Q1-26 release, Integrated Report 2025). The Q4/FY25 and Q3-25 releases on saudiexchange.sa returned HTTP 403 and were not obtained; fetch them manually in a browser.

## 20. Credit core: add1 ingest

`source/maaden_extracted_inputs_add1.csv` (97 rows) is appended to `assumptions.csv` by `scripts/ingest_add1.py`, values as strings, mapped by column name because the source column order differs. Existing rows are unchanged. Scenario settings are separate rows with source `ANALYST`. The four PLACEHOLDER rows are present in the file but no credit code reads them. `scripts/ingest_extracted.py` rebuilds the file from the first extract only, so running it requires re-running `ingest_add1.py`.

## 21. Credit core waterfall

- Net debt = borrowings - cash - time deposits, leases excluded: the company's own definition, and it reproduces the reported 1.3x. Leases-in is reported beside it.
- Annual steps 2026-2030 from the 31-Dec-25 audited balance sheet: it is the last audited base. H1-26 balance sheet is pending.
- Maturities are refinanced: gross debt follows free cash flow only, so a maturity changes nothing in the debt path. Refinancing risk is shown separately in the maturity table, not modeled.
- Cash and time deposits are held constant: all surplus or deficit goes through debt, so net debt moves one-for-one with free cash flow.
- EBITDA flat in nominal SAR with no EBITDA from new capacity: conservative, since capex earns nothing in the horizon. Capex and flat EBITDA are both nominal; no inflation is applied (the inflation row is a PLACEHOLDER and is not read).
- If capex is low enough for D to go negative, interest turns into income at the same rate. Not floored: the tested region has D well above zero, and a floor would add a kink for no benefit.
- +100 bp "floating share only" is a blended rate r + floating share x 1%, with the share held at its 31-Dec-25 value (fixed sukuk share of principal). Applying it to all debt is computed beside it as a bound.
- Breakeven reports the upper end of the bisection bracket, so L_2030 is just above x at that capex. Bracket width is in `credit_capex_search_tol`.
- Tax base uses `tau_eff`, which includes severance fees; FY25 D&A and NCI dividends held flat.

## 22. Excel model verification

Formulas not machine-verified: LibreOffice is not installed on the build machine, so no spreadsheet engine recalculated the workbook. `tests/test_credit_xlsx.py` evaluates the Metrics, Waterfall and Maturities formulas with a small Python evaluator and matches `src/credit.py` within 0.01, at three capex levels. That checks logic and references, not Excel itself. The file has no cached values, so previewers show blanks until Excel opens and calculates it (full calculation on load is set).

## 23. Stochastic credit core (Tier 2)

- Zero-drift GBM, E[P_t] = P_0: no view on commodity direction. The log-price drift is -sigma^2/2 so the price itself has no expected change.
- Sigma from monthly log returns, price_fit_start to price_anchor_date, annualized by sqrt(12), ddof = 1: same estimator as v0.1, so aluminium matches its 0.1590.
- Correlation from the same monthly window, applied unchanged to annual shocks via Cholesky. This assumes annual correlation equals monthly; it is not tested.
- Annual steps. Each year's price is one GBM step used as that year's average. Corrected in Tier 3: an earlier version of this note said this overstates volatility. Section 25 shows the sqrt(12) sigma is below the 12-month volatility in the same data, so Tier 2 volatility is more likely too low than too high. Left as specified.
- Start at the FY25 Pink Sheet average so sigma = 0 reproduces Tier 1. Prices at the anchor differ from it, so the first year's change is not centred on current prices.
- Q = FY25 production for each segment. For aluminium this exceeds primary sales volume (section "Input notes"), so the aluminium sensitivity is on the high side. Gold is the only price driver for the BMNM segment.
- Costs fixed: phosphate input costs (for example ammonia, sulphur) do not move with DAP, so DAP moves EBITDA one-for-one. DAP is the largest single driver.
- EBITDA is not floored. EBITDA <= 0 gives infinite leverage, a breach. Debt can go negative on good paths and then earns interest at r; same rule as Tier 1.
- CI: p_hat +/- 1.96 s / sqrt(n/2), s the std of antithetic pair means, clipped to [0, 1]. 1.96 is in `credit_mc_ci_z`.
- Common random numbers: one Z array for all capex levels. With leverage increasing in capex on each path, the breach probability is monotone by construction.
- 'Breakeven' in the headline table means the flat-EBITDA Tier 1 breakeven for that threshold.

## 24. Funding-gap test

Confirmed by the owner: the cumulative reading is correct, because liquidity is a stock.

The funding cap is applied to the cumulative deficit (the rise in gross debt since 31-Dec-25), not to each year separately: liquidity is a stock, and a facility drawn in one year is gone the next. Applied year by year, the same cap would almost never bind. No new facilities are added, so this asks what happens on today's committed funding. All cash counts as usable because the minimum-cash row is a PLACEHOLDER and is not read, which makes the test lenient. Refinancing is still assumed, so a maturity does not use up the cap. The flag does not change the debt path, so Tier 1 and Tier 2 numbers are unchanged.

## 25. Is GBM defensible? (Tier 3 diagnostics; the Tier 2 model is unchanged)

Window: the Tier 2 fit window, 201 monthly log returns. Prices are nominal, because no CPI snapshot is in `inputs/`.

| | Aluminium | DAP | Gold |
|---|---|---|---|
| Lilliefors p (normal returns) | 0.215 | 0.001 (table floor) | 0.437 |
| Excess kurtosis | 0.20 | 4.95 | -0.04 |
| AR(1) phi on log price | 0.982 | 0.983 | 1.008 |
| Small-sample bias, -(1+3 phi)/n | -0.020 | -0.020 | -0.020 |
| Bias-corrected phi | 1.002 | 1.002 | 1.028 |
| ADF p | 0.451 | 0.405 | 0.974 |
| Half-life, raw phi (months) | 38 | 39 | none |
| Lag-1 autocorrelation of returns | 0.22 | 0.25 | 0.29 |
| 12-month variance ratio | 1.47 | 1.34 | 1.85 |
| Sigma, monthly x sqrt(12) | 0.159 | 0.235 | 0.123 |
| Sigma, overlapping 12-month returns | 0.193 | 0.272 | 0.168 |

The K-S p-values in `credit.json` use estimated parameters and are too high, so Lilliefors is the one to read.

**Verdict: defensible as a simple baseline, not as the final word on levels.**

- Unit root: ADF does not reject for any of the three, and bias correction takes phi to about 1 or above. These data give no evidence for mean reversion, so a random walk is not contradicted. ADF has low power in 16 years of data, so this does not prove there is no mean reversion either. If the raw half-lives of 38-39 months for aluminium and DAP were right, a five-year GBM would be too wide.
- Normality: acceptable for aluminium and gold. Rejected for DAP, which has fat tails, and DAP is the largest EBITDA driver. GBM understates DAP's extreme monthly moves.
- Independence: rejected in spirit. Positive return autocorrelation and variance ratios above 1 mean sqrt(12) understates 12-month volatility by 14-26% in sigma terms. Part of this is expected because Pink Sheet prices are monthly averages, which builds in autocorrelation. Tier 2 sigmas are more likely too low than too high on this count.

The errors point in opposite directions: the missing cost response and possible mean reversion would overstate the spread, while the low sigma understates it. The net effect on breach probabilities is not measured.

## 26. Aluminium margin diagnostic

`scripts/al_margin_diag.py` regresses quarterly aluminium EBITDA on realized price x production x FX, Q1-25 to Q2-26 (all 6 quarters with the three rows). Result: slope 0.65 (95% CI -0.32 to 1.63), intercept -755 SAR m (-3,510 to 1,999), R2 0.46. With 6 points the CI includes both 0 and 1, so this neither supports nor rejects the anchor's slope of 1. Q2-25 uses the stored realized price of 2,600 (the 2,701 conflict is in the input notes).

The unit-cost anchor (b 1.0632, c 2,208 USD/t, calibrated on H1-26) has a slope of 1 by construction and an intercept of about -2,056 SAR m at mean production. It fits Q1-26 and Q2-26 to within 10 SAR m by construction and under-predicts all of 2025: by 340, 293, 270 and 1,035 SAR m for Q1 to Q4.

Alumina effect: Q2-26 alumina sold at 315 USD/t against a cost of 355, a loss of 40 USD/t. On Q2-26 production that is -65 SAR m; Q1-26 is +52 (315 vs 285), so H1-26 nets to about zero. FY25 was strongly positive (422 vs 325): +688 SAR m on all 1,891 kmt produced, or +125 on the 344 kmt reported as sold. An anchor calibrated on H1-26 therefore carries almost no alumina margin, which pushes it below 2025 actuals.

Alumina explains only part of the v0.1 back-test miss. The FY25 gap is 1,631 SAR m (2,211 predicted, 3,842 actual). Alumina's +125 to +688 covers 8% to 42% of it, and the upper end assumes all alumina produced earns the external margin. The rest is unexplained here; FRP sales and the production-based Q are candidates that were not tested. The note on the Q2-26 `alumina_realized_usd_t` row says the alumina loss "explains" the miss, which is stronger than this result supports. The row is unchanged.

## 27. Output analysis and regression choices

- Sample size: n >= z^2 s^2 / eps^2, with eps = 0.005 (absolute) or 10% of the pilot p (relative). Reported with s^2 from iid paths, and from antithetic pair means (n in pairs, doubled to paths). A pilot of 100 is noisy, so these are rough.
- Variance reduction: plain run with the same seed and n; CRN compared with a second antithetic run at seed `credit_oa_second_seed`, SE = sqrt(se_a^2 + se_b^2).
- Regression X: each commodity's correlated shocks summed over five years and divided by sqrt(5), which is standard normal. Y: L_2030 at guidance capex. CIs cluster on antithetic pairs, because the two paths in a pair are not independent.
- Infinite leverage: paths with EBITDA_2030 <= 0 cannot enter OLS. The uncapped fit excludes them (208 of 10,000) and is dominated by near-zero EBITDA paths (R2 0.04). A second fit caps L at `credit_reg_cap_x` and keeps every path (R2 0.77). Both are reported, so no outlier is removed silently. The cap is arbitrary; read the capped fit for relative size, not as a precise slope.

## 28. Overnight queue: how heavy results are stored

`scripts/run_all.py --full` runs `scripts/run_overnight.py`, which writes one file per item to `results/overnight/`. The normal run reads those files and merges them into `results/credit.json` under the key `overnight`, so `pytest` stays fast and the numbers do not change between runs. Key paths in the docs read `overnight.<item>.<field>`.

## 29. Tail metrics (Q2)

- Grid: capex 0 to 22,000 in steps of 500, so the low-capex tail is visible. Guidance is one point on the grid, not a forecast.
- Quantiles are order statistics, because leverage can be +inf and interpolation breaks on it.
- ES of L_2030 is infinite at every capex level on the grid, since about 2% of paths have EBITDA_2030 <= 0 and those sit inside the worst 5%. That is the honest value, and it is reported. Two finite versions sit beside it: L_2030 capped at `on_tail_cap_x`, where the cap sets the answer to a large degree; and net debt 2030 / FY25 EBITDA, which fixes the denominator and so measures debt alone.
- Covenant level q95 is the leverage limit that would be breached with only 5% probability: a covenant would need to sit there for the path to pass 95% of the time. Not a statement about Ma'aden's real covenants.
- Reverse stress: uniform multiplier (1 - h) on every year's EBITDA. Reported for the flat FY25 EBITDA and per path. "By 2030" means max over the years, so at zero capex the first year binds; this has a closed form that the test checks.
- CIs: order-statistic binomial for quantiles, pair bootstrap for capped ES. Both are approximate.

## 30. Corporate gap resampling (Q3)

Each annual gap is the sum of four draws with replacement from the five quarterly gaps with rows (Q2-25 to Q2-26), independent across years and paths and independent of prices. Q1-25 has no row and was not derived. Five points is very few, so this shows the size of the effect, not a fitted distribution. The Q2-26 gap rests on the rounded 3.9bn headline group EBITDA. The resampled mean is 4 x 372.6 = 1,490, against the FY25 fixed 1,440, so the comparison includes a small level shift as well as the added variance; it was not re-centred because that would no longer be pure empirical resampling.

## 31. Importance sampling (Q4)

The queue asks for a capex point with crude p < 5% for P(max L > 3.0). None exists on this model: p is about 5.1% at zero capex and rises from there, so the condition cannot be met at x = 3.0. The method is run at capex 0 to 4,000 at x = 3.0 anyway, and at capex 0 with x = 5.0 (about 4%), which does meet it. The shift is one-step cross-entropy: the mean of the standard normals on breaching pilot paths, from a separate stream. IS paths are iid, not antithetic, and crude is iid at the same n, so the SE ratio isolates the IS effect. The shift is fixed before the IS run, so the estimator is unbiased. The event is broad (many ways to breach across 15 shocks), so one mean shift can only capture part of it, and the gain here is modest compared with a single sharp tail.

## 32. OU alternative price model (Q5)

- Data: CPIAUCSL from FRED, committed as `inputs/cpi_monthly.csv`; `scripts/fetch_fred.py` fetches by hand and `run_all.py` never does. The source has no value for October 2025 (no data published), so that one month is log-linearly interpolated. CPI ends in September 2026, so the real series stops there, one month before the price anchor; no extrapolation.
- Real money: prices are in FY25 money. The model applies no inflation, because the inflation row is a PLACEHOLDER and is not read. Costs are flat too, so real prices against flat costs are consistent.
- Fit: AR(1) on monthly log real prices, same window as Tier 2. Kendall correction phi_c = phi_hat + (1 + 3 phi_hat)/n. Both are carried, because the correction moves half-lives a lot and neither is clearly right: Kendall is the less biased, but the bias formula is approximate near 1.
- Gold has phi >= 1 under both, so it falls back to a real zero-drift GBM at its own sigma. A mean-reverting fit there would be an assumption the data does not support.
- This revises section 25, which tested nominal prices. On real prices ADF rejects a unit root for aluminium (p = 0.006), is borderline for DAP (p = 0.07), and does not reject for gold (p = 0.94). Half-life CIs are very wide: aluminium 6 to 170 months, DAP 6 months to none. The verdict there stands for gold only; for aluminium the data favours mean reversion in real terms.
- Same standard normals as GBM (CRN), with correlation from AR(1) residuals. Differences are paired.
- Model risk is large: at zero capex P(max L > 3.0) is about 5.2% under GBM and under 1% under OU, and the curves cross at high capex, because OU has less upside. Part of the OU effect is level: DAP's fitted theta is below the FY25 average. No model is selected here; both are reported.

## 33. Rolling-origin backtest (Q6)

Origins are monthly from 10 years after the data start, 1990-01, which avoids the gold fixed-price era; each refit uses the trailing 120 months. GBM forecasts nominal price with zero drift, as in Tier 2. OU forecasts real log price and is scored against realized real price, using CPI that would not have been known at the origin date, so it is slightly favoured. Bands come from 2,000 draws, reused at every origin. 12-month hits overlap, so CIs use Newey-West with 11 lags; a plain CI would be far too narrow. The 2020-22 fan uses one fit ending December 2019 with no refit, and uses Kendall-corrected phi for OU; for its nominal comparison it deflates with realized CPI.

## 34. Aluminium collar (Q7)

- Black-76: F0 = October 2026 Pink Sheet aluminium, since there is no forward data. Sigma = historical annualized (Tier 2 value), since there is no implied volatility data; section 25 suggests that sigma is on the low side. r = effective_interest_rate, a SAR all-in borrowing rate and not a USD risk-free rate; it does not change the zero-cost strike ratio because both premiums share the same discount factor.
- Floor 90% of F; call strike solved so premiums match. Quantity is a share of FY25 production with no basis: the hedge settles on the Pink Sheet price, not the realized price.
- Annual roll: strikes reset to the same ratios of the previous model-year price. The first year's F is the model's P0 (FY25 average), not the actual spot, so the collar is at the money against the model's own path. Strike levels at actual spot are reported separately. The ratio does not depend on F, so the zero-cost property holds at every roll.
- P vs Q: priced under Q, where the futures price is a martingale. Breaches simulated under P. Under zero-drift GBM the two coincide for this asset, so expected P&L is zero by construction; the test confirms it. Results under the OU P are shown as a case where the hedge has non-zero expected value at Q prices.
- P&L enters EBITDA, and so tax and leverage, on the view that realized hedge gains count as operating earnings under hedge accounting. A lender's covenant definition may differ. No credit charge, margin or transaction cost.
- Settlement uses the model's annual price at year end, which is a simplification: the model treats that price as the year's average. Q8 tests an average-price settlement.

## 35. Asian collar (Q8)

Arithmetic average of 12 month-ends, priced by MC with the closed-form geometric average as a control variate; beta is estimated on the same sample, a bias of order 1/n. The zero-cost call strike is solved on frozen draws, so premiums match exactly on those draws and only within MC error on fresh ones; the fresh gap and its SE are reported. In the breach simulation, monthly prices inside each annual step come from a Brownian bridge between that year's start and end prices, so the annual law and the EBITDA path are unchanged, and the bridge uses separate antithetic draws. Averages have lower variance than end prices, so both premiums are lower and the call strike is closer in.

## 36. Capex deferral (Q9)

The decision is taken at the start of each year on last year's leverage, using FY25 actual for the first year, because the rule can only use what is known then. Above the trigger, defer the fraction of planned capex. At or below it, spend the backlog at up to the same annual amount. EBITDA falls by ROIC x the backlog at the end of the year two years earlier: capex earns from two years after spending, so a delay loses that return until two years after it is finally spent. Commodity EBITDA has no explicit capex return, so this reads the base path as already including the plan's returns. The ROIC grid is an analyst grid, not a forecast. Backlog unspent at 2030 flatters 2030 debt; its mean is reported with every row, because a rule can look good simply by pushing spend past the horizon.

## 37. Disruption module (Q10)

Compound Poisson events per commodity, independent across aluminium and DAP and independent of prices. Gaps and durations are pre-drawn at unit scale and then scaled, so a change in lambda or mean moves the same events rather than drawing new ones. Duration has a chosen mean with exponential or symmetric triangular shape on (0, 2 x mean). Overlaps add and a year caps at 12 months; events are cut at 2030. Lost EBITDA is haircut x outage share of year x sensitivity x realized price: lost revenue with costs held fixed, which is the severe end, since some variable cost would fall. No insurance, inventory drawdown or rerouting. The grid is a scenario grid, not a calibrated frequency. Historical event citations TODO (Salman).

## 38. Floating-rate risk (Q11)

Vasicek is fitted by OLS AR(1) to monthly-mean SOFR, April 2018 to October 2026. That is over five years, so DFF is reported only as a comparison. Blank SOFR days are holidays and are left out of the monthly mean; November 2026 is partial and is left out. The start state is December 2025, the balance date; the reference level is the FY25 mean, because the FY25 effective rate already embeds that level. All-in rate = effective rate + floating share x (short rate - FY25 mean). The floating share is 1 - fixed_rate_share from inputs, and it assumes all non-sukuk debt reprices with the short rate at once. Each model year uses the mean of its monthly rates. Rates are independent of commodity prices, which is a simplification: no fitted link is used. Vasicek allows negative rates, there is no floor, and the share of paths that touch zero is reported.

Swap: a share of floating debt pays the 5-year annual-pay par rate from the Vasicek closed form with market price of risk 0, because there is no swap curve in the inputs. So the swap is fair under the fitted model apart from the path-dependent debt balance. The swapped notional moves with debt and has no margin, CSA or credit charge. Proxy flag: Ma'aden's debt is mostly SAR (SAIBOR). The peg links them, but the SAIBOR-SOFR spread is not modeled.

Weak identification: the fit gives phi = 0.995, half-life about 11 years, and theta about 6.8%. The sample runs from near zero to a hiking cycle, so theta is an extrapolation and not a view on rates. Eight years cannot pin down an 11-year half-life. Over five years the path barely reaches theta, so the effect is limited: the 5-year swap rate is 4.28%. Because the curve slopes up, a swap on a shrinking balance pays above floating early when debt is highest, which is why it has a positive expected cost at low capex and close to zero at high capex.

## 39. Policy optimization (Q12)

- Configs: hedge {0, 50, 75%} x deferral {none, 30% above 2.25x, 50% above 2.0x} x swap {0, 50%} = 18, on common draws (GBM prices, Vasicek rates, 100,000 paths). ROIC is held at 10%, the middle of the Q9 grid.
- Cost = minus hedge P&L + EBITDA forgone + extra interest caused by the swap. Lower debt from deferring is not credited as a saving, because it is a timing shift. Under zero-drift P the hedge has zero expected cost by construction, and no fee is modeled, so cost ranks deferral and swaps but cannot rank hedges. That is a limit of the setting, not a finding.
- "delta = 1 percentage point": breach outputs use 1 point directly. Cost outputs have no percentage on their own, so cost is expressed as a percentage of FY25 EBITDA a year, with delta 1 point. This interpretation is mine; Salman should confirm it.
- Reps are antithetic pair means, which are iid. KN uses Bonferroni-style constants and tolerates CRN. Subset is the standard pairwise rule; adding 10 reps a stage repeats the look, so its alpha is nominal. Formulas are standard Kim-Nelson (2001), since L15 is not in the repo.
- Feasible = sample P(max L > 3.0) <= limit. Selection is shown at each capex on the grid. With zero-capex breach near 5%, the 5% limit is close to infeasible, so frontiers at 10, 25 and 50% are shown as sensitivity only.
- Frontier rule (owner decision, 2026-11-05, plan section 4): s* = max flat capex with UCB95[p_hat(s)] <= p_max, so the answer does not flip with the seed when the true p sits on the limit. Selection feasibility uses the same UCB. Limits: 5% (the constraint) and 10% for comparison.
- No-policy edge: at zero capex the true breach probability is about 5%. Two independent 1,000,000-path runs at a constant rate give 5.06% and 5.05%, and Q4 importance sampling gives 5.08%. Both are above the 5% limit, so with no policy the 5% frontier is infeasible even at zero capex; the UCB rule reports this as None. An earlier point-estimate rule gave 21 to 64 SAR m on 100,000-path streams that happened to land low; that version is superseded.
- Why zero capex already breaches about 5% of the time (model-risk caveat): costs are held fixed, so a price fall passes in full to EBITDA, and the leverage ratio's denominator falls faster than revenue. DAP has the highest volatility of the three and drives the result: at zero capex (100,000 paths, constant rate) breach is 4.97% with all three volatile, 0.00% with DAP sigma set to zero, 1.09% with aluminium sigma zero and 2.92% with gold sigma zero (`zero_capex_breach_by_volatility_source`). Under Vasicek rates the 1M-path runs give 5.00% [4.96, 5.04] and 5.03% [4.98, 5.07], so there the UCB is also above 5%. A model with variable costs, mean-reverting prices (Q5 OU gives under 1%) or management response would give a lower number. So the infeasibility is partly a property of this model, not only of the balance sheet.
- Selection reading: most KN and subset picks at the 18-config level are ties inside the 1-point delta. A config with a small cost variance and an expected cost near zero stops at the first stage, so "hedge 75%" being picked means hedging is modeled as free and is not evidence that 75% is optimal.
- Frontier s* by SAA: bisect flat capex on fixed draws. Deferral can break pathwise monotonicity in capex, so s* assumes it; the n-doubling check and fresh stream test the result. Fresh stream and doubled n use different seeds from the search.

## 40. Variance-reduction summary (Q13)

One table, with SE with and without each technique at the same number of paths. Antithetic: pair-mean SE against an independent non-antithetic stream of the same size. CRN: SE of a paired difference on shared draws against the SE of the same difference from two independent streams. The capex step comparison is a small difference, where CRN matters most. Control variate and importance sampling rows are copied from Q8 and Q4, which already ran both estimators on equal n. The CRN-hedge row's "without" SE treats the hedged run's flags as iid, which slightly overstates it, since that run is antithetic; this is labelled in the row.

## 41. Excel Policies and Frontier sheets (Q14)

The two sheets hold values copied from results/overnight, with a "not live" label in A1, because the simulations cannot run as spreadsheet formulas. They are added after the formula sheets, and a test checks that the formula sheets are cell-for-cell the same as a build without them. Frontier cells read "infeasible" when the UCB is above the limit even at zero capex.

## 42. Draft documents (Q15)

The draft report and slides outline are generated by `scripts/build_draft_report.py`, and each number is printed with its credit.json key path; a test resolves every cited path. Interview answers and the README table are generated in the same way, so the documents cannot drift from the results. All are marked DRAFT: the wording is the agent's, and Salman should rewrite the prose in his own voice before submission.
