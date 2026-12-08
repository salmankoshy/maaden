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

phi, the floating share, is 1 - fixed-rate borrowings / principal (FY25 FS Note 46.1.2; sukuk and SIDF are fixed, section 53; until 2026-11-13 it was the sukuk only), used by the +100 bp shock (section 21) and the Vasicek item (section 38). C_min, a minimum cash balance, is not modeled: cash and time deposits are held at the 31-Dec-25 level, and every deficit is borrowed. All maturities are refinanced at the same all-in rate; the funding-gap test (section 24) is the check on whether that is plausible against the liquidity stock.

## 13. Tax: effective rate definition (zakat + tax over profit before zakat and tax)

tau_eff = (zakat - income tax credit + severance fee) / profit before zakat and tax, FY25, from the inputs row `tau_eff`. It is applied to max(EBITDA - D&A - interest, 0): no loss carry-forward and no deferred tax. Including the severance fee (a mining levy) roughly sextuples the rate against the ex-severance figure in the row's note. Because the severance fee is not strictly a profit tax, applying it to profit is an approximation; Owner decision (2026-11-13): keep it in tau (income-based); fixed-charge sensitivity in section 48.

## 14. Natural hedge: market-linked vs administered input costs

Not built. Costs are fixed in every model, so a fall in product prices reaches EBITDA in full, with no offset from cheaper inputs (gas, sulphur, ammonia, alumina, power). That is the main structural reason the zero-capex breach probability is near 5% (section 39). Final build: costs are now an axis (pass-through beta, section 43); fixed costs are the beta = 1.0 stress. Splitting costs into market-linked and administered parts needs cost-line data and input price series that are NOT_FILLED (Integrated Report 2025 segment cost notes; Pink Sheet sulphur and natural gas).

## 15. Disruption scenario parameters and sources

See section 37. Rates {0, 0.1, 0.25, 0.5} a year, mean durations {1, 3, 6} months and haircuts {25, 50%} form an analyst scenario grid, not a calibrated frequency. Superseded by section 49: events cited in `inputs/disruption_events.csv`; a 12-month mean was added.

## 16. Collar strike reference (model-implied forward, zero cost)

See section 34. There is no forward curve in the inputs, so F is the price at each roll: the October 2026 spot for quoted strike levels, and in simulation the previous model year's price with the FY25 average at the first roll. Zero cost is enforced by solving the call strike; because the strike ratio does not depend on F, the collar is zero-cost at every roll. A model-implied forward under zero drift equals spot, so the two references coincide in this model.

## 17. Deferral cost definition

See section 36. Cost = EBITDA forgone, ROIC x backlog lagged two years, with ROIC on an analyst grid {0, 5, 10, 15%}. The policy search (section 39) holds ROIC at 10%. Lower debt from deferring is not counted as a saving, and backlog unspent at 2030 is reported but not charged, which flatters deferral; both are stated with each result.

## 18. Antithetic CI method; multiplicity correction

Antithetic pairs (Z, -Z): p-hat is the mean of pair means, CI from the sample std of pair means over n/2 pairs, normal approximation (95%). With zero hits the CI is replaced by the rule-of-three bound; since section 55 it is 3/(n/2), over the independent pairs. No multiplicity correction in v0.1 (two thresholds, reported separately).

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

- Unit root (nominal prices): ADF does not reject for any of the three, and bias correction takes phi to about 1 or above. These data give no evidence for mean reversion, so a random walk is not contradicted. ADF has low power in 16 years of data, so this does not prove there is no mean reversion either. If the raw half-lives of 38-39 months for aluminium and DAP were right, a five-year GBM would be too wide. On CPI-deflated prices ADF does reject for aluminium (p = 0.006, entry below); that is the real-price result the OU model uses.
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

Compound Poisson events per commodity, independent across aluminium and DAP and independent of prices. Gaps and durations are pre-drawn at unit scale and then scaled, so a change in lambda or mean moves the same events rather than drawing new ones. Duration has a chosen mean with exponential or symmetric triangular shape on (0, 2 x mean). Overlaps add and a year caps at 12 months; events are cut at 2030. Lost EBITDA is haircut x outage share of year x sensitivity x realized price: lost revenue with costs held fixed, which is the severe end, since some variable cost would fall. No insurance, inventory drawdown or rerouting. The grid is a scenario grid, not a calibrated frequency. Historical events are cited in section 49.

## 38. Floating-rate risk (Q11)

Vasicek is fitted by OLS AR(1) to monthly-mean SOFR, April 2018 to October 2026. That is over five years, so DFF is reported only as a comparison. Blank SOFR days are holidays and are left out of the monthly mean; November 2026 is partial and is left out. The start state is December 2025, the balance date; the reference level is the FY25 mean, because the FY25 effective rate already embeds that level. All-in rate = effective rate + floating share x (short rate - FY25 mean). The floating share is 1 - fixed_rate_share from inputs, (70.4% since section 53: all debt except the sukuk and SIDF loans), and it assumes that share reprices with the short rate at once. Each model year uses the mean of its monthly rates. Rates are independent of commodity prices, which is a simplification: no fitted link is used. Vasicek allows negative rates, there is no floor, and the share of paths that touch zero is reported.

Swap: a share of floating debt pays the 5-year annual-pay par rate from the Vasicek closed form with market price of risk 0, because there is no swap curve in the inputs. So the swap is fair under the fitted model apart from the path-dependent debt balance. The swapped notional moves with debt and has no margin, CSA or credit charge. Proxy flag: Ma'aden's debt is mostly SAR (SAIBOR). The peg links them, but the SAIBOR-SOFR spread is not modeled.

Weak identification: the fit gives phi = 0.995, half-life about 11 years, and theta about 6.8%. The sample runs from near zero to a hiking cycle, so theta is an extrapolation and not a view on rates. Eight years cannot pin down an 11-year half-life. Over five years the path barely reaches theta, so the effect is limited: the 5-year swap rate is 4.28%. Because the curve slopes up, a swap on a shrinking balance pays above floating early when debt is highest, which is why it has a positive expected cost at low capex and close to zero at high capex.

## 39. Policy optimization (Q12)

- Configs: hedge {0, 50, 75%} x deferral {none, 30% above 2.25x, 50% above 2.0x} x swap {0, 50%} = 18, on common draws (GBM prices, Vasicek rates, 100,000 paths). ROIC is held at 10%, the middle of the Q9 grid.
- Cost = minus hedge P&L + EBITDA forgone + extra interest caused by the swap. Lower debt from deferring is not credited as a saving, because it is a timing shift. Under zero-drift P the hedge has zero expected cost by construction, and no fee is modeled, so cost ranks deferral and swaps but cannot rank hedges. That is a limit of the setting, not a finding.
- "delta = 1 percentage point": breach outputs use 1 point directly. Cost outputs have no percentage on their own, so cost is expressed as a percentage of FY25 EBITDA a year, with delta 1 point. This interpretation is mine; Salman should confirm it.
- Reps are antithetic pair means, which are iid. KN uses Bonferroni-style constants and tolerates CRN. Subset is the standard pairwise rule; adding 10 reps a stage repeats the look, so its alpha is nominal. Formulas are standard Kim-Nelson (2001), since L15 is not in the repo.
- Feasible = sample P(max L > 3.0) <= limit. Selection is shown at each capex on the grid. With zero-capex breach near 5%, the 5% limit is close to infeasible, so frontiers at 10, 25 and 50% are shown as sensitivity only.
- Frontier rule (owner decision, 2026-11-05, plan section 4): s* = max flat capex with UCB95[p_hat(s)] <= p_max, so the answer does not flip with the seed when the true p sits on the limit. Selection feasibility uses the same UCB. Limits: 5% (the constraint) and 10% for comparison.
- No-policy edge: at zero capex the true breach probability is about 5%. Two independent 1,000,000-path runs at a constant rate give 5.04% and 5.06% (`overnight.q12_optimize.zero_capex_no_policy_large_sample`), and Q4 importance sampling gives 5.08%. Both are above the 5% limit, so with no policy the 5% frontier is infeasible even at zero capex; the UCB rule reports this as None. An earlier point-estimate rule gave 21 to 64 SAR m on 100,000-path streams that happened to land low; that version is superseded.
- Why zero capex already breaches about 5% of the time (model-risk caveat): costs are held fixed, so a price fall passes in full to EBITDA, and the leverage ratio's denominator falls faster than revenue. DAP has the highest volatility of the three and drives the result: at zero capex (100,000 paths, constant rate) breach is 4.97% with all three volatile, 0.00% with DAP sigma set to zero, 1.09% with aluminium sigma zero and 2.92% with gold sigma zero (`zero_capex_breach_by_volatility_source`). Under Vasicek rates the 1M-path runs give 5.00% [4.96, 5.04] and 5.03% [4.98, 5.07], so there the UCB is also above 5%. A model with variable costs, mean-reverting prices (Q5 OU gives under 1%) or management response would give a lower number. So the infeasibility is partly a property of this model, not only of the balance sheet.
- Selection reading (superseded by section 67): most KN and subset picks at the 18-config level are ties inside the 1-point delta. A config with a small cost variance and an expected cost near zero stops at the first stage, so "hedge 75%" being picked means hedging is modeled as free and is not evidence that 75% is optimal.
- Frontier s* by SAA: bisect flat capex on fixed draws. Deferral can break pathwise monotonicity in capex, so s* assumes it; the n-doubling check and fresh stream test the result. Fresh stream and doubled n use different seeds from the search.

## 40. Variance-reduction summary (Q13)

One table, with SE with and without each technique at the same number of paths. Antithetic: pair-mean SE against an independent non-antithetic stream of the same size. CRN: SE of a paired difference on shared draws against the SE of the same difference from two independent streams. The capex step comparison is a small difference, where CRN matters most. Control variate and importance sampling rows are copied from Q8 and Q4, which already ran both estimators on equal n. The CRN-hedge row's "without" SE treats the hedged run's flags as iid, which slightly overstates it, since that run is antithetic; this is labelled in the row.

## 41. Excel Policies and Frontier sheets (Q14)

The two sheets hold values copied from results/overnight, with a "not live" label in A1, because the simulations cannot run as spreadsheet formulas. They are added after the formula sheets, and a test checks that the formula sheets are cell-for-cell the same as a build without them. Frontier cells read "infeasible" when the UCB is above the limit even at zero capex.

## 42. Draft documents (Q15)

The draft report and slides outline are generated by `scripts/build_draft_report.py`, and each number is printed with its credit.json key path; a test resolves every cited path. Interview answers and the README table are generated in the same way, so the documents cannot drift from the results. All are marked DRAFT: the wording is the agent's, and Salman should rewrite the prose in Salman's own voice before submission.

## 43. Pass-through axis instead of a fixed-cost base (final build, 2026-11-13)

Problem: Tier 2 held segment costs fixed, so every dollar of price move reached EBITDA (pass-through beta = 1). DAP volatility alone then put zero-capex breach near 5% (section 39). That is a property of the cost assumption, not of the balance sheet.

Tried first: estimate beta per segment by OLS of quarterly segment EBITDA on realized price x production x FX, Q1-25..Q2-26 (`src/passthrough.py`, `credit.json` key `passthrough_regression`). Result: not identifiable. Aluminium 0.65 [-0.32, 1.63] on 6 quarters; phosphate 1.52 [-2.13, 5.17] on 4; gold 0.83 [-0.05, 1.72] on 4. The phosphate point estimate is above 1 and its price-only version is negative, because Q2-26 DAP volume fell 28% while price rose (Hormuz, section 49): DAP price-only -0.78 [-2.43, 0.88] (95% t-intervals, 2-4 residual degrees of freedom). Every price x volume interval contains 1, so the data cannot reject costs being fixed, and cannot reject much lower values either.

Decision (owner, 2026-11-13): beta is an axis, not an estimate. Every Tier 2 result is reported on beta in {0.5, ..., 1.0} (`passthrough.surface_high`), with full result blocks at 0.5, 0.75 and 1.0 (`passthrough.by_beta`) shown side by side. beta = 1.0 is the fixed-cost stress and stays at the legacy keys (`stochastic.*`, `overnight.qN`); other passes are `overnight.qN__beta0.50` etc. All beta values share the same pre-drawn shocks, so differences across beta are paired (`passthrough.zero_capex_paired_diff_high`).

Why 0.5 at the low end: roughly where the aluminium regression centres, leaving room for input costs (sulphur, ammonia, alumina, power) that move with product prices. A judgement, not an estimate. Sourcing the cost-of-sales split from the FY25 notes is the further work that would replace the axis with a number.

Implementation: `credit_mc.load_model(beta=...)` sets `sens = beta x rev_sens` and keeps `rev_sens`, the revenue slope. Collars still settle on `q_fx`. One off-axis case puts gold at 1.0 with the other two at beta (`passthrough.sensitivity.gold_beta_1`), because gold costs do not plausibly move with the gold price.

## 44. Disruption losses use the revenue slope at every beta

An outage removes volume. While a plant or port is shut its costs mostly continue, so lost revenue is lost EBITDA whatever beta is. `disruption.lost_ebitda` uses `rev_sens`, not `sens`. This keeps the module at its documented severe end; a test checks the loss is identical at beta 0.5 and 1.0.

## 45. Debt currency split (Note 35.11)

Rows `debt_ccy_usd_m` and `debt_ccy_currency` (FY25 FS Note 35.11, p.183, checked against `source/integrated_report_2025.pdf`). Drawdown balances in USD m: PIF 1,422.15, GOSI 994.37, financial institutions 159.09 (USD); Murabaha 3,244.77, SIDF 1,061.33, Murabaha working capital 253.33, Wakala 28.99 (SAR); sukuk 1,510.31.

The note labels the sukuk row "(SAR)". Note 35.6(b) on the same page says the group issued USD 1.5bn of international sukuk in February 2025 (USD 750m at 5.25% due 2030, USD 750m at 5.50% due 2035) and redeemed the SAR 3,500m SAIBOR sukuk. 1,510.31 matches USD 1.5bn, and the 2024 column's 933.33 matches SAR 3,500m, so the "(SAR)" label looks carried over from 2024. Owner decision: classify the sukuk as USD. Result: 47.1% USD and 52.9% SAR of drawn debt; of floating debt (sukuk and SIDF fixed, section 53), 42.2% USD and 57.8% SAR (`credit.json` key `debt_currency`). The rounded rows sum to 8,674.34 against the stated 8,674.36; the stated total x 3.75 equals `debt_principal_total` within 0.1.

pdftotext puts the note's values on the wrong lines; rows were mapped by the order of the 8 labels and the 8 FY25 values.

## 46. Floating-rate driver: SOFR as the common factor

The whole floating share is driven by one SOFR-fitted Vasicek path (section 38). 42% of floating debt is USD and reprices on SOFR-type rates directly; 58% is SAR and reprices on SAIBOR. The riyal is pegged at 3.75 (SAMA statement, `fx_sar_per_usd` source), so SAMA policy rates follow the Fed and SAIBOR moves with SOFR; the spread between them is not modeled. FRED has no Saudi interbank series (the OECD-style ID returned 404 on 2026-11-13); SAIBOR history is published by SAMA and LSEG and is not in the repo. Stated as a limitation.

## 47. Drift: zero nominal

Decision (owner, 2026-11-13): zero nominal drift. Zero real drift needs an expected-inflation input, and `pi_expected_inflation` is a PLACEHOLDER that may not feed a published number. Zero nominal drift is a small negative real drift, slightly conservative for a credit view.

## 48. Severance fee: kept in tau_eff, with a fixed-charge sensitivity

Base keeps the severance fee inside tau_eff (section 13; owner decision: it is income-based). Unsourced caveat raised in planning: if part of the fee is a royalty on mineral value, it does not fall to zero when profit does. Sensitivity `passthrough.sensitivity.severance_fixed`: the FY25 fee (1,258.03) as a fixed annual charge, with tau on income recomputed without it (2.43%). Owner to confirm the fee's legal basis.

## 49. Disruption grid: cited events (replaces the TODO in sections 15 and 37)

`inputs/disruption_events.csv` holds four rows, each with dates, a quoted measured effect, URL and retrieval date:
- Tanker War, May 1981 to Aug 1988 (Strauss Center): commercial shipping -25%, at most 2% of ships disrupted.
- Red Sea / Bab el-Mandeb, Nov 2023 to Nov 2025 (BIMCO and Clarksons via SWZ Maritime): Suez DWT transits 51-64% below 2023 in every quarter since 2024, still 60% down in January 2026.
- Strait of Hormuz, from 28 Feb 2026, ongoing at retrieval (Wikipedia, secondary): tanker traffic near zero at first; oil flows 82% of pre-war by 21 Oct 2026.
- Ma'aden in 2026 (Quantum Commodity Intelligence; production numbers match the Q2-26 release p.1): Q2-26 DAP output -28% YoY, ammonia -64%, ammonia guidance withdrawn, exports through Hormuz "opportunistic".

Mapping: haircut 0.25 matches DAP -28% and the Tanker War -25%; 0.5 matches the Red Sea transit fall. All three events lasted longer than the old 6-month maximum mean, so a 12-month mean was added (`on_dis_means`). The rate lambda stays an uncited scenario grid: three events in 45 years cannot be fitted. The duration law (exponential vs triangular) is a model-risk comparison with no citation.

Consequence beyond the grid: the model starts from FY25, before the 2026 Hormuz closure. Q1-Q2 2026 actuals already contain its effect. The disruption module is a scenario overlay on that start, not a forecast of the current event.

## 50. Importance sampling when the pilot has no breaches

At beta 0.5 the zero-capex event is so rare that a 1,000-path pilot has no breaches, and the one-step cross-entropy shift (section 31) is undefined. Q4 now uses multi-level cross-entropy (Rubinstein and Kroese): each round raises the level to the (1 - rho) quantile of max leverage, capped at the threshold, and updates the shift with likelihood-ratio weights over the elite paths (`on_is_ce_rho` 0.1, `on_is_ce_max_iter` 10). When the pilot already has breaches the one-step shift is used unchanged, so beta = 1.0 results do not move.

## 51. Outputs written to a chosen directory

`run_all.py --out-dir PATH` (or `MAADEN_OUT_DIR`) writes every output under PATH. Tests use a temp dir, so `pytest` no longer rewrites `results/`. The Excel file is saved with fixed timestamps (`price_anchor_date`), so reruns give identical bytes. The overnight cache is read from the output dir if present, else from the committed `results/overnight`.

## 52. Literals moved out of code

The Q4 limit, Q5 curve capex points, Q5 percentiles, Q13 collar ratio, Q2 figure capex points and the Excel ROIC filter now come from `assumptions.csv` (`on_opt_limit`, `on_curve_capex_points`, `credit_mc_ebitda_percentiles`, `on_vr_collar_ratio`, `on_tail_figure_capex`, `on_opt_roic`). The Tier 2 capex grid now starts at 0 (`credit_mc_capex_low`, was 10,000), because the frontier sits below 10,000.

## 53. Floating share corrected to the interest rate risk note

Until 2026-11-13 the model treated everything except the sukuk as floating (`fixed_rate_share` 0.1741, floating 82.6%). That was an analyst assumption ("other facilities floating"), not a filing number. FY25 FS Note 46.1.2 (p.192) states it directly: fixed-rate borrowings 9,643.64 and variable-rate borrowings 22,885.19 (SAR m), summing to `debt_principal_total`. Fixed minus the sukuk (5,663.64) is 3,980.00, which is the SIDF balance (USD 1,061.33m x 3.75) to the riyal, so SIDF loans are fixed-rate too. The same note says no interest rate swaps were held at 31 December 2025 (`interest_rate_swaps_held`).

Change: `credit.floating_share` = 1 - `fixed_rate_borrowings` / principal = 70.4%. This lowers the 100 bp shock cost from 268.7 to 228.85 a year and moves `breakeven_capex_shock_floating`, Q11 (rate risk and swaps) and the Q12 frontier (its swap configs and Vasicek rate). All other beta = 1.0 results are unchanged from credit-core. Plain reason: the audited note gives the number, so the assumption goes.


## 54. Zero-hit intervals and checked claims in generated documents

A normal-approximation CI on a proportion with zero hits is [0, 0], which claims certainty. Every such estimate merged into `credit.json` (Tier 2 and all overnight items) now carries the rule-of-three upper bound 3/n (`zero_hit_bound_k`) and a `zero_hit_bound` flag (`report_utils.zero_hit_bounds`). The cached overnight files keep the raw [0, 0]; the bound is applied when they are merged.

Generated documents state some qualitative claims ("zero-capex breach rises with pass-through", "only deferral moves breach by more than a point", "the curves cross at high capex"). Each is checked against the numbers by `claim()` in `scripts/build_draft_report.py` before the text is written; if a rerun breaks one, the build stops instead of printing a sentence the results no longer support.

## 55. Audit response: filing-calibrated pass-through, rule of three over pairs

The independent audit (`docs/AUDIT.md`) found that FY25 FS Note 46.1.3 (p.192) gives the effect of a 10% price move on profit, with other variables constant. Aluminium (1,006.14) and gold (628.62) match the model's revenue slope at FY25 prices almost exactly (implied pass-through 0.997 and 0.999). Phosphate (345.03) is about a fifth of the model's 1,752 (0.197). The note sits under provisional-pricing risk and does not state its phosphate price or volume basis, so it is not adopted as the base. It is run as a Tier 2 case, `passthrough.sensitivity.filing_note_46_1_3`, and reported beside the axis. Per-segment pass-through is the note's figure over 10% of FY25 segment revenue (aluminium 0.92, gold 1.00, phosphate 0.17; owner's specification, 2026-11-14); the ratio to the model's own price slope (0.997, 0.999, 0.197) is kept as a cross-check. Segment revenue is the plainer denominator: it needs no assumption about which price series the company shocked. Plain reason: it is the only filing number on cost pass-through, but its basis is unclear, so it informs the axis rather than replacing it. Owner decision pending.

Rule of three: with antithetic pairs only the n/2 pair means are independent, so the zero-hit bound is 3/(n/2), not 3/n (audit F6). Applied in `analysis.py`, `credit_passthrough.ci` and `report_utils.zero_hit_bounds`; for the few iid streams this is conservative.

## 56. +100bp: model against the company's figure

The model charges 1% on year-end variable-rate borrowings (Note 46.1.2: 22,885.19), which is 228.85 a year. The company reports 333.83 for FY25 and 480.81 for FY24. No year-end balance reproduces those: they are 1.46% and 1.52% of variable borrowings and 1.03% and 1.33% of all principal. So the company's figure is not 100bp on year-end principal; it may use average or peak balances drawn during the year, or include rate-linked items other than borrowings, but the note does not say, so this is not reconciled. Plain reason: the model uses the balance a lender sees at the test date; the company's number is reported beside it (`rate_sensitivity_vs_filing`), and the all-debt shock in Tier 1 is the nearer bracket.

## 57. Input verification (Dec 1 run): capex guidance kept at 15,500

Every checklist row was checked against `source/` (`docs/input_verification.md`). All values match. Pages 128 and 131 of the Integrated Report have no text layer; they were rendered and read, and the cited pages are right. The sukuk row in Note 35.11 is labelled "(SAR)" in the PDF; it stays USD (Note 35.6(b): USD 1.5bn issue; the FY24 value equals SAR 3,500m / 3.75).

Capex guidance: 15,500 cites the Q4/FY25 release, which is not in `source/`. The only in-repo source (Q1-26 release p.3) says "approximately $4.2 billion", which is 15,750 at the peg. Conservative choice: keep 15,500 as the base marker, so every existing result reproduces, and report 15,750 as a named case (row `capex_guidance_2026_usd`, item 4). Plain reason: a rounded "approximately" figure should not overwrite a cited exact one, and the gap (1.6%) is smaller than one capex grid step.

## 58. Note 46.1.3 is a revenue-coverage figure, not a cost pass-through estimate

Gold's sensitivity is exactly 10% of gold revenue in both years, and the note holds all other variables constant, so the company applies 10% to a revenue base with costs fixed. Phosphate's base (3,450 SAR m in FY25) is about 17% of phosphate revenue and matches no disclosed revenue, volume, marketing-agreement or receivables line (`docs/input_verification.md`, item 2). The likeliest reading is that it covers only provisionally priced phosphate sales. The filing-calibrated case is kept and its label changes: it is a lower bound on phosphate price exposure, not evidence that costs absorb DAP moves. The base case is unchanged. Plain reason: the note measures which sales reprice at once; the model needs how much of a lasting price move reaches EBITDA.

## 59. Phosphate 3 ramp (switchable, off in the base)

`load_model(ramp=True)` scales phosphate segment EBITDA, including its price term, by 1 + ramp share x capacity / FY25 DAP production in each model year. Only the start year is sourced: first production in 2027 (IR p.16 and p.17; the Q2-26 release says commissioning starts at the end of 2026). No document in `source/` gives a capacity, ramp shape or plant margin, so these are ASSUMPTION rows:
- capacity 1,500 kmt;
- ramp 0 / 25 / 50 / 75 / 90% of capacity in 2026-2030. Slow and short of nameplate, which is the conservative choice for a credit view.
- New tonnes earn the FY25 segment EBITDA per tonne (9,683 / 6,723 kmt, about SAR 1,440/t) and follow DAP at beta x revenue slope.

At FY25 prices that adds 540 rising to 1,944 SAR m a year by 2030, and 2030 leverage at the guidance marker falls from 2.45x to 1.93x. Phosphate 3 capex is already inside the capex grid, so none is added.

Every Tier 2 block (beta 0.5 / 0.75 / 1.0 and the filing case) is rerun with the ramp on the same draws (`passthrough.p3_ramp`), with paired on-minus-off differences.

Ramp off is the default and reproduces every earlier number exactly; tests check this. At beta 1.0 the ramp slightly raises zero-capex breach, because more tonnes means more DAP price exposure. Plain reason: the plant is inside the horizon and its capex is already in the numbers, so leaving out its EBITDA biases leverage up. Its size is not sourced, so it is a switch, not the base.

## 60. Named capex cases beside the guidance marker

Five flat annual capex levels for 2026-2030 are reported at each pass-through value and in the filing case, with the ramp off and on, on the same draws (`passthrough.named_capex`, `results/tables/credit_named_capex.csv`):

| Case | SAR m | Source |
|---|---|---|
| zero | 0 | none |
| FY25 actual | 6,907.88 | IR p.131 |
| H1-26 run-rate | 7,527.22 | interim p.11 additions 3,763.61 x 12/6 |
| guidance | 15,500 | the base marker |
| guidance (Q1-26 USD 4.2bn) | 15,750 | Q1-26 release p.3 |

The run-rate simply doubles the half year. It ignores seasonality and the second-half commissioning of Phosphate 3, so it is a level, not a forecast. Each case is flat for five years, like the grid. Plain reason: the headline at guidance assumes more than twice the capex actually spent in FY25 and H1-26, so the reader needs both numbers side by side.

## 61. Intervals on pair means everywhere (audit F7, F8)

With antithetic pairs only the n/2 pair units are independent. This applies everywhere:
- Proportions and means use the pair-mean normal interval, as before.
- Quantiles and other non-linear statistics use a percentile bootstrap that resamples whole pairs (`src/ci_utils.py`, `on_tail_n_boot` = 200 draws, `on_ci_tail` = 2.5%). Unlike a normal interval, it stays valid when the sample holds +inf leverage.

F7:
- The Q2 covenant-level (q95 of max L) and CFaR intervals now use the pair bootstrap. The iid binomial order-statistic intervals are kept beside them (`*_ci_iid_orderstat`) for comparison.
- In the Q13 collar CRN row, the "without" SE now comes from two independent iid streams, the hedged one with its own prices. Before, it treated the hedged antithetic run as iid.

F8: every point estimate that was printed bare now has an interval next to it. Existing fields are unchanged; the intervals are added as `*_ci` keys. They cover:
- Tier 2 EBITDA percentiles and the non-positive-EBITDA share;
- v0.1 leverage and EBITDA percentiles;
- all Q2 tail metrics and breach curves;
- Q3, Q9, Q10 and Q11 proportions, Q9 backlog, Q10 lost EBITDA;
- Q5 breach curves and EBITDA percentiles;
- the Q6 2020-22 inside-band shares (Newey-West, 11 lags, because consecutive months of one fan are autocorrelated; the hit count is stored too);
- the Q12 selection probabilities and costs;
- every variance reduction factor (an approximate F interval on a ratio of variances; exact only for normal samples);
- the Tier 2 pilot sample sizes (a chi-square range from the pilot variance).

The Q12 frontier s* has no closed-form interval. Its sampling range is given instead by the same bisection on the point estimate and on the LCB (`gbm_<limit>_range`), like the Tier 2 frontier.

Plain reason: a number without its precision cannot be compared with a limit, and treating paired draws as independent understates that precision.

## 62. H1-26 re-anchor as a labelled sensitivity (FY25 audited stays the base)

`passthrough.sensitivity.h1_26_reanchor` starts from the 30-Jun-26 interim balance sheet (unaudited; interim p.8). Borrowings are 33,174.86, cash 10,079.71 and time deposits 474.62, so net debt is 22,620.5. EBITDA is LTM Q3-25 to Q2-26, 16,420, which gives 1.378x; the interim's H1-26 underlying EBITDA of 7,515.59 (p.17) checks the two quarters.

Segment EBITDA and the corporate gap are their LTM sums. Start prices are the Pink Sheet average over the same twelve months, the prices that EBITDA was earned at.

The first model step is H2-26: flows are scaled by 0.5, and the first price shock by sqrt(0.5) in sigma. Leverage is still tested at each 31 December. Rate, tax, D&A, NCI dividends and undrawn facilities stay at their FY25 / 31-Dec-25 values. The draws are the same as the base.

Because the half-year step only removes H1-26, which has already happened, the guidance case spends 7.75bn less capex. That is the main reason its guidance breach is lower.

Plain reason: the audited FY25 base is the owner's decision. The interim is unaudited but newer, so it sits beside the base and the reader sees how much the start date moves the answer.

## 63. Filing-calibrated case at 100,000 paths

The Note 46.1.3 case (per-segment pass-through 0.916 / 0.166 / 1.000, decisions 55 and 58) is rerun at `on_opt_n_paths` = 100,000 antithetic paths with seed 42. These are fresh draws at that size, so the case is not a superset of the 10,000-path run (`passthrough.sensitivity.filing_note_46_1_3.block_100k`).

Q12 (18 policy configs, Vasicek rates, KN selection and the UCB frontier) now also runs at the filing betas as an extra overnight pass (`overnight.q12_optimize__filing`, table `credit_q12_frontier_filing.csv`). Like the 0.5 and 0.75 passes, it skips the 1M-path edge check. Plain reason: the 10,000-path Tier 2 grid gives the frontier only to 0.5bn and the policy frontier had not been run at this case.

Read the case as a lower bound on phosphate exposure (decisions 58), not as a calibration.

## 64. Hand-written final report beside the generated one (Dec 7 run)

`scripts/build_final_docs.py` used to overwrite `docs/final_report.md` on every rebuild. It now writes `docs/final_report_generated.md`, which keeps every number next to its `credit.json` key and is still checked by the tests. `docs/final_report.md` is the submitted report, written from `docs/draft_report_submit.md` in the course structure, and every number in it is copied from the generated file or read from `credit.json`. Plain reason: a rebuild must never erase the owner's prose, and the keyed file is the audit trail for the prose one.

## 65. Annual-scale calibration beside the monthly base (review fix)

The base estimates sigma and correlation from monthly log returns and applies them to annual steps. The project's own diagnostics (section 25) show 12-month variance ratios of 1.3 to 1.9, and the 12-month backtest bands cover less often than 90% (section 33). Monthly co-movement also understates annual co-movement: aluminium and DAP move almost independently month to month but together over a year.

Change: `credit_mc.calibration_estimates` reports both scales with 95% intervals. Monthly sigma uses a chi-square interval on n - 1 returns and monthly correlation a Fisher-z interval on n. The annual scale uses overlapping 12-month log changes (`calib_annual_horizon_months`) for the point estimates. Overlapping changes are not independent, so their intervals use the number of non-overlapping 12-month windows, 16 here, as the sample size. A calendar-year-average correlation is stored as a cross-check. `load_model(calib=...)` switches to the annual sigma, the annual correlation, or both. Every Tier 2 block, the named capex cases and the Q12 frontier and selection (`overnight.q12_optimize__annual_beta*`) are rerun on the same draws.

Monthly stays the base: it uses every observation, and the annual estimates rest on 16 independent years, so their intervals are wide. The annual case is reported beside the base in the main tables. The frontier is read as the range between the two, and the base is stated to understate joint downside risk. Plain reason: the model steps annually, so the annual estimate is the relevant one, but it is too noisy to be the only one.

## 66. New-capex EBITDA sensitivity (review fix)

The base gives capex no EBITDA inside the horizon (section 11). The sensitivity `passthrough.sensitivity.capex_return` lets each year's capex earn `capex_return_roic` (10%, the middle of the deferral ROIC grid) from `capex_return_lag_years` (2) after it is spent. Constant capex c then adds 0.1c in 2028, 0.2c in 2029 and 0.3c in 2030. It is applied to the EBITDA paths before the waterfall, on the same draws. It does not double-count Phosphate 3: the ramp switch is a separate case, and this one is a generic return on all capex. Plain reason: capex that earns nothing biases leverage up, and a reader needs to know whether the headline depends on it.

## 67. Policy selection at guidance capex (review fix; replaces the zero-capex reading in section 39)

At zero capex the deferral rules have nothing to defer, so configurations that differ only in deferral are the same policy. Under zero drift the collar is free, so the cost ranking among feasible configurations only reflects noise. The old zero-capex result, KN "keeps three 75% collar configurations", was an artifact and is withdrawn.

Change: `selection_guidance` in every Q12 pass runs subset selection and KN on P(max L > 3.0x) at the guidance capex, where the policies differ by up to 10 or more points. Configurations with identical breach flags on every path are merged first (`optimize.distinct`). Antithetic pair means are averaged in batches of `on_opt_sel_batch_pairs` (100), so the inputs to KN and subset selection are close to normal; KN assumes normal outputs, and a single pair mean takes only the values 0, 0.5 and 1. KN's variance estimates use the first `on_opt_sel_n0_batches` batches. Common random numbers are allowed, because KN works on variances of differences. The cost of each configuration is reported beside it, not used for selection.

Indifference zone: 1 point of breach probability (`on_opt_delta_pts`). At guidance, the no-policy breach curve rises by several points per SAR 1bn of annual capex (`delta_justification`), so 1 point is worth about SAR 0.2bn a year of capex. That is less than the precision of any capex plan, so a lender would not prefer one policy over another for a smaller difference.

## 68. Importance sampling diagnostics (review fix)

Every Q4 row now carries `is_reliable`. An IS estimate is reliable only if its effective sample size is at least `on_is_min_ess` (1,000) and its mean likelihood-ratio weight, whose expectation is 1, lies within 1.96 standard errors of 1. Crude estimates with no hits get the iid rule-of-three bound 3/n. At pass-through 0.5 the multi-level cross-entropy shift is large, the weights collapse onto a few paths, and the estimate fails both checks. There the report relies on the crude bound, not on IS. Plain reason: an IS estimate with a dozen effective paths and an interval a few percent wide is false precision.

## 69. Outage rate supported by the cited history (review fix)

`on_dis_lambda_history` = 0.0667 a year: three distinct Gulf or Red Sea shipping events in `inputs/disruption_events.csv` (Tanker War 1981, Red Sea 2023, Hormuz 2026) over the 45 years 1981 to 2026. The Ma'aden Hormuz row is the same event, so it is not counted twice. Q10 adds `history_rows` at this rate for every mean duration and haircut. The grid rows, up to 0.5 a year, are relabelled as stress scenarios in the report and on the slide. Three events cannot pin the rate down, so this is the base outage case, not a calibration.


## 70. Joint confidence and the beta = 1.0 "none" (review fixes B8, B14)

Many intervals are read together in the report (Lecture 13 slide 28, Lecture 14 slide 10). Three families, three answers:

- **Frontier search over the capex grid: no correction needed.** Higher constant capex never lowers leverage on any path (`test_breach_is_pathwise_monotone_in_capex`), so estimated breach is monotone in capex, and so is its upper bound wherever breach is below 50% and above zero hits (`test_upper_bound_is_monotone_below_half`). A frontier that is too high therefore needs the one interval at the first truly infeasible capex to fall below the limit. That has probability at most 2.5% (the upper tail of a 95% two-sided interval), however many grid points are searched. The grid is a search, not many separate tests.
- **Policy table (section 6.4), 15 paired differences: Bonferroni.** Each difference is already paired on common random numbers, which makes each interval tight. Pairing does not make 15 intervals hold together, so `joint_ci.policy_table` widens each to z = 2.94 (alpha / 30). Every conclusion survives except the collar at beta = 0.75, whose interval now includes zero. The collar at 0.5 already included zero.
- **Named-capex levels (section 6.2), 12 intervals: Bonferroni.** z = 2.87; the widest joint half-width is about 1 point, which changes no comparison in the report.

Beta = 1.0 "none": the two independent 1M-path runs pool to 5.047% (5.018 to 5.077%) with constant rates and 5.017% (4.987 to 5.046%) with Vasicek rates (`joint_confidence.zero_capex_beta_1_pooled_1m`). The constant-rate result is statistically above 5% by under 0.05 points, which is not a practical difference. "None" is a knife-edge, not a finding that zero capex is unsafe. It also rests on unfloored segment EBITDA (decision 71).

## 71. Floor, fit-window and threshold sensitivities (review fixes B14, B11, B20)

- `segment_ebitda_floor`: each segment's EBITDA floored at `sens_seg_ebitda_floor` (0), a curtailment proxy: a loss-making segment would cut output rather than lose money for years. Not the base, because Ma'aden's curtailment costs and take-or-pay terms are not disclosed.
- `fit_window`: sigma and correlation fitted from `sens_fit_start_alt` (2000) instead of 2010, same draws.
- `threshold_sweep`: breach at zero and guidance capex and the 5% grid frontier at 1.5x to 4.0x, base EBITDA paths. The 2.5x row is the "second threshold" of section 7.

## 72. Grid and frontier runs are nested samples; outage-rate interval (review round 3, A2 and C)

- **Why the 10,000-path grid and the 100,000-path check can disagree "beyond their intervals".** Both start from seed 42, and NumPy fills a generator in order, so the grid's 5,000 antithetic pairs are the first 5,000 pairs of the 100,000-path run. The two estimates are nested, not independent, and overlapping or non-overlapping intervals are the wrong test. Nothing in the model differs between them. `credit_passthrough.nested_check` compares the first 5,000 pairs with the other 45,000 on paired-pair means (`passthrough.grid_vs_100k` in credit.json). The Note 46.1.3 filing case at guidance capex runs high in the first block (difference +0.76 points, z = 2.84), which is ordinary sampling luck in one block of a nested sample; the report cases agree within |z| < 0.5. The Q12 frontier runs differ from the grid for a different reason: they use their own stream (seed + 1000), Vasicek floating rates and bisection instead of a 500m step. The report says which kind of comparison each table makes.
- **Outage rate.** The cited history is 3 events in 45 years. The rate carries a Garwood exact Poisson interval (chi-square quantiles on 2k and 2k + 2), `disruption.poisson_rate_ci`, stored as `outage_rate_history` in credit.json: 0.067 a year (0.014 to 0.195). Three events cannot pin the rate down, so the outage case is a scenario, not an estimate.
