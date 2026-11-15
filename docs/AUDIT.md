# Independent audit (item G)

Run 2026-11-13 by a fresh agent with no context beyond the repo path and the build-plan audit prompt, on commit 5cb0f31, read-only. It checked every input row it could locate against the PDFs in `source/`. Its raw report is reproduced below the disposition table, unedited apart from formatting.

## Disposition

| ID | Severity | Finding (short) | Disposition |
|---|---|---|---|
| F1 | high | Phosphate sensitivity is about 5x FS Note 46.1.3; aluminium and gold match | **Partly fixed.** Verified on p.192: 345.03 / 1,006.14 / 628.62 SAR m per 10%. Rows `commodity_sens_10pct` added. New case `passthrough.sensitivity.filing_note_46_1_3`: implied pass-through is aluminium 0.997, phosphate 0.197, gold 0.999, and the 5% frontier is 9.0bn. It is reported beside the axis in all documents, and "cannot be estimated from the filings" was reworded. **Not made the base:** the note sits under provisional-pricing risk and does not state its phosphate price or volume basis, so the owner decides (FINAL_REPORT open decision 1). Overnight items Q2-Q13 were not rerun at this case. |
| F2 | high | Stale FY25 anchor; H1-26 interim in `source/` unused | **Limitation.** The FY25 base is the owner's decision (start prices, plan note 1). The "H1-26 pending / not obtained" text is corrected in the README, and the 1.38x figure and v0.1 period mismatch are stated. Re-anchoring is an open decision. |
| F3 | high | Constant 15.5bn capex with no new-capacity EBITDA drives the headline | **Partly fixed.** The memo and final report now show deterministic 2030 leverage at guidance (2.45x) and FY25 actual capex (6.9bn) next to the probabilities. The README no longer calls zero new-capacity EBITDA "conservative" and names Phosphate 3. A capex-schedule case is further work. |
| F4 | medium-high | Liquidity cap assumes the RCF lives to 2030 | **Limitation, labelled.** Row `rcf_maturity` (Note 35.9) added. The memo and final report state that the cap assumes renewal. A time-varying cap is further work. |
| F5 | medium | Outage module mis-costed; "largest single risk" overclaims | **Fixed (claims) / limitation (model).** "Largest single risk" is reworded to "largest effect in an uncalibrated outage grid". Q2-26 context added: group EBITDA +3% YoY, and the release attributes the volume fall to sulfur supply and logistics. Costing at full revenue stays a stated limitation. |
| F6 | medium | Rule-of-three uses n, not n/2 pairs | **Fixed.** `k/(n//2)` in `src/analysis.py`, `src/credit_passthrough.py` and `src/report_utils.py`; tests updated; docs say 3/(n/2). |
| F7 | medium | iid formulas on antithetic data (Q2 tail quantiles, Q13 collar CRN row) | **Limitation.** Listed in final report Limitations. The fix needs Q2 and Q13 reruns at three pass-through values. |
| F8 | medium | Point estimates without CIs; "CIs on every estimate" overclaims | **Fixed (claim) / limitation.** The proposal-promises row now reads "Partly" and lists the point-estimate quantities. |
| F9 | medium | More precision than inputs justify | **Partly fixed.** The memo explains that "infeasible" at 1.0 means zero-capex breach is about 5%, at the limit, and the final summary quotes both 1M-path runs. The 1e-10 IS figure is removed from the draft. Rounding of tables is unchanged. |
| F10 | medium | Segment EBITDA linear, unfloored | **Limitation.** Stated in "physically reasonable" and in the memo cell note. |
| F11 | low | +100bp cost 228.85 vs filing 333.83 | **Limitation.** Row `rate_sens_100bp_filing` added; the gap is stated, not reconciled. |
| F12 | low | tau_eff includes one-offs | **Limitation** (final report). |
| F13 | low | Two opposite volatility biases | **Limitation** (final report). |
| F14 | low | Missing AUDIT.md; no transcripts; git hash without dirty flag; guidance 15,500 vs 15,750 | AUDIT.md now exists. Transcripts and guidance verification are on the owner's checklist. The git-hash flag is a limitation. |
| F15 | low | Time deposits 219.42 vs 224.98 interim comparative; Q2-26 group EBITDA rounded | **No change** (trivial; the 3,900 rounding was already a stated limitation and the interim confirms 3,900.6). |
| F16 (owner, 2026-11-14) | | Owner review of Note 46.1.2 / 46.1.3: (a) floating share must use fixed-rate borrowings incl. SIDF (0.7035), with the floating split ~42% USD / 58% SAR; (b) explain the +100bp gap to the company's 333.83; (c) implied pass-through on segment revenue is Al 0.92, gold 1.0, phosphate 0.17 | **Fixed.** (a) was already in 5cb0f31 (decisions 53) and the auditor checked those rows, so it was not a miss; (b) the auditor raised the gap (F11) but did not test it: the company figure exceeds 1% of all year-end principal in both FY25 and FY24, so it cannot be 100bp on any year-end balance; now reported with both years (`rate_sensitivity_vs_filing`, decisions 56); (c) the auditor used the model price slope as denominator (0.20); the filing case now uses segment revenue (0.17) with the slope as cross-check (decisions 55). Frontier at 5% in that case moves from 9.0bn to 9.5bn. |
| PLACEHOLDER / literals | | No PLACEHOLDER row feeds a result; no financial literals in `src/` | None needed. |
| Input rows | | Every row it located matches its source; some rows cite an image-only page (p.128, p.131) whose values are on other pages; `capex_mine_properties` / `capex_cwip` could not be located | Owner checklist: fix page citations for the image-only pages; verify the two capex rows. |

## Raw report

### Audit of the Ma'aden capex stress test (branch `final`, HEAD 5cb0f31)

Nothing in the repo was changed. `pytest` passes (193 tests, temp basetemp/out-dir) and `git status` is still clean.

**Bottom line.** Every row I could check against a filing in `source/` transcribes correctly. The weak points are calibration (the DAP exposure is about 5x what the audited sensitivity table implies), a stale start point (FY25, while the H1-26 interim statements are in `source/`), the capex assumption (15.5bn a year for five years, earning nothing, drives the headline more than price risk does), liquidity (the funding stock includes an RCF that expires in December 2027), and a few statistical lapses plus over-precision around the 5% limit.

**F1 — high — Phosphate EBITDA sensitivity is about 5x the company's audited figure.** `src/credit_mc.py` `load_model` (`rev = q*fx*b`); `dap_production_kmt` / `dap_realized_usd_t` FY25. Evidence: FY25 FS Note 46.1.3, integrated report PDF p.192, effect of a 10% price move on profit before zakat, tax and severance: phosphate "345,025,329", aluminium "1,006,143,905", gold "628,624,683". Model at pass-through 1.0 (`stochastic.sensitivity_sar_m_per_usd` x 10% of p0): aluminium 3.834 x 263.2 = 1,009, which matches 1,006; gold 1.829 x 344.2 = 629, which matches 629; DAP 25.57 x 68.5 = 1,752 against 345, which is 5.1x. DAP is the factor that drives breaches (DAP volatility at zero takes zero-capex breach from 4.97% to 0.00%, `overnight.q12_optimize.zero_capex_breach_by_volatility_source`). The filing implies a phosphate pass-through of about 0.2, outside the 0.5-1.0 axis. This contradicts "Pass-through cannot be estimated from the filings" (draft L18; final L7). Caveat: the filing does not say what volume basis the phosphate figure uses. Fix: add the three Note 46.1.3 rows to `assumptions.csv` and run phosphate at about 0.2 (per-segment pass-through) as a reported case, or explain why the disclosure does not apply.

**F2 — high — Stale anchor; the H1-26 interim is in `source/` but unused.** README ("H1-26 balance sheet not yet obtained" / "pending"); `decisions.md` sections 6 and 21; `nd_anchor_period`. `maaden-q2-2026-report.pdf` p.8 (30-Jun-26, SAR k): borrowings non-current 30,965.58, current 2,209.29; cash 10,079.71; time deposits 474.62; net debt 22,620.5. LTM EBITDA = Q3-25 4,276 + Q4-25 4,629 + H1-26 7,515.59 (p.17) = 16,420.6, so leverage is 1.38x, not 1.34x. H1-26 cash capex was 3,763.6 (p.10: 438.9 + 257.2 + 3,064.7 + 2.8). Working capital absorbed about 3.3bn; operating cash flow was 2,083 against 3,563 in H1-25. Period mismatch in v0.1: `current_leverage.reported_basis_ltm_q2_26` = 1.317x divides Dec-25 net debt by Jun-26 LTM EBITDA. Start prices: Tier 2 treats 2026 as a fully random year from FY25 Pink Sheet averages (Al 2,632 / DAP 685 / gold 3,442) while Oct-26 prices are 3,061 / 803 / 4,105, 16-19% higher. The repo's own start-price sensitivity cuts P(max L > 3x) at guidance from 56.6% to 27.6% at 1.0 and from 46.5% to 20.9% at 0.5, and zero-capex breach from 5.22% to 0.63%. Fix: add H1-26 rows, re-anchor at 30-Jun-26, simulate H2-26 plus 2027-30, and correct the "pending" text.

**F3 — high — The capex assumption, not price risk, drives the headline.** Guidance is 15,500 a year flat for 2026-30 (77.5bn in total) earning no EBITDA. FY25 capex was 7.0bn (IR p.16, "full-year 2025 CAPEX was 7.0 billion"; csv `capex_total_fy25` 6,907.88). H1-26 was 3.76bn, an annual run-rate of about 7.5bn. Deterministic `waterfall_at_guidance` leverage reaches only 2.45x in 2030; the 46-57% breach probabilities come mainly from the median path drifting up to the threshold (at 0.5, median L2030 is 2.76x, my recomputation). New capacity is inside the horizon: Phosphate 3 Phase 1 is "due to come online by the end of the year" (Q2-26 release p.1). The README's "no EBITDA from new capacity, which is conservative" understates how much this matters. Fix: capex cases at the FY25 actual and the H1-26 run-rate, a simple Phosphate 3 EBITDA ramp, and deterministic L2030 next to every probability.

**F4 — medium-high — The funding stock assumes the RCF lives to 2030.** `credit.funding_gap` (cap = `metrics.liquidity` 25,252.97); README funding-gap section; memo "liquidity SAR 25,253m". Note 35.9 (p.183): renewed "18 December 2022 ... Repayment of the loan is five years from the date of signing", so the 11,250 RCF ends December 2027. The 3,200 undrawn Murabaha working-capital facility is "due during the year 2027 to 2030" (35.7). Without renewals the cap from 2028 is about 14,003 or less, yet the funding-gap breakevens have their first gap year in 2030. Fix: make the cap time-varying, or label it "assumes RCF renewal".

**F5 — medium — The outage module is mis-costed and contradicted by 2026.** `disruption.lost_ebitda` (costed at `rev_sens`, i.e. full revenue with costs fixed, independent of prices); decisions sections 44 and 49. The Red Sea Suez transits down 51-64% was rerouting, not lost volume, yet it maps to a 50% volume haircut, and the rate lambda has no citation. In the real 2026 Hormuz episode Q2-26 group EBITDA was "up 3% YoY" (release p.1) and H1-26 was 7,515.6 against 7,254.0 (interim p.17), because the DAP price rose 28%. "Year-long export outages ... are the largest single risk tested" (final_report L7) describes a corner of an uncalibrated grid. Fix: back-test on H1-26, cost lost volume at variable margin, and drop or qualify the claim.

**F6 — medium — Rule-of-three uses n paths instead of n/2 independent pairs.** `src/analysis.py:24` (`hi=k / n`), `src/credit_passthrough.py` `ci()` (`ZERO_HIT_K / r["n"]`), `src/report_utils.py:75`. With antithetic pairs only the n/2 pairs are independent, so the bound is 3/(n/2). README v0.1 "p < 0.0003" should be 0.0006; final, draft and memo at 0.5 "0.00% to 0.03%" should be 0.06%; `dap_sigma_zero` 0.003% should be 0.006%. Fix: `k/(n//2)` in all three places.

**F7 — medium — iid formulas applied to antithetic data.** `src/tail.py` `order_stat_ci` (binomial order statistics; its docstring says "approximate under antithetic pairing") feeds `covenant_level_q95_ci` and `cfar_ci` (Q2). In `scripts/run_overnight.py` (~L470) the Q13 collar CRN row computes `iid(h)` with `h` from the antithetic stream `E_a` ("treated as iid"), so that VRF is not like-for-like. Fix: `tail.pair_bootstrap_ci` for the quantiles; draw `h` from the iid stream `E_q`.

**F8 — medium — Simulation estimates published without a CI.** README 2030 EBITDA P5/P50/P95 2,016 / 14,116 / 36,862 and v0.1 P95/median leverage; memo "backlog SAR 12,650m" (`mean_backlog_2030`); Q10 `lost_per_year`; Q2/Q5 breach curves; VRFs 3.7 / 26.5 / 583; Q12 frontier values s* (9.2bn, 4.9bn, 0.5bn), which have only a point and `s_star_at_2n`. final_report L141 says "CIs on every simulation estimate", which is false. Fix: `pair_ci_mean` for means and a pair bootstrap for quantiles and VRFs, or drop these numbers.

**F9 — medium — More precision than the inputs justify.** (a) "No policy infeasible at 5%" at 1.0 rests on 5.0x% against a 5.00% limit: 1M constant-rate runs 5.035% [4.99, 5.08] (seed 4042) and 5.059% [5.02, 5.10] (seed 4043); 1M Vasicek 5.007% [4.965, 5.048]; Q12's own 100k 4.967% [4.84, 5.10]; fresh stream 4.898%. The "75% collar frontier 0.5bn (SAR 473m)" is the collar nudging about 5.0% to 4.8%. (b) IS p = 4.56e-10 (SE 6.9e-12) at 0.5 is the Gaussian tail of a linear model, not a credit number. (c) "12,576 vs 38,044 paths needed" comes from a 100-path pilot (50 pairs). (d) Breakevens to SAR 1m, liquidity 25,252.97 and probabilities to 0.01 pts while pass-through alone moves zero-capex breach from 0% to 5%. Fix: say "about 5%, at the limit", round to 0.5bn and 1 point, drop the 1e-10 figure.

**F10 — medium — Segment EBITDA linear and unfloored.** `credit_mc.group_ebitda`, no curtailment or cost floor. At 1.0, 2.46% of paths reach 2030 EBITDA <= 0 and P5 is 2,016 against FY25 16,159; phosphate EBITDA turns negative at about a 55% DAP fall. The memo's "infeasible" cell at 1.0 is an artefact of this. Fix: floor segment EBITDA (for example at minus fixed cash cost) or say so in the memo cell.

**F11 — low — Rate shock does not match the filing.** Model +100bp costs 228.9 (22,885 floating x 1%, `metrics.rate_shock_cost`); Note 46.1.2 (p.192) discloses "(333,830,896)". Fix: reconcile or cite the filing figure beside the model's.

**F12 — low — tau_eff (14.98%) bakes in one-offs.** Zakat 373.24 is current-year 485.60 less a prior-year credit of 112.36 (Note 42.2, p.188); the income-tax credit of 129.14 is included. Severance / PBT: FY24 165.6 / 4,687 = 3.5%; FY25 1,258 / 10,030 = 12.5%; H1-26 280.1 / 4,653 = 6.0%. H1-26 all-in rate 12.5%. Minor effect on results.

**F13 — low — Two volatility biases of opposite sign, not reconciled.** An annual GBM point price used as the annual average roughly triples year-1 variance; sigma from monthly-averaged Pink Sheet volatility x sqrt(12) understates it (variance ratios 1.34-1.85, `input_diagnostics`). Net effect undocumented: backtest under-coverage says the price bands are too narrow, while EBITDA at 1.0 is too wide.

**F14 — low — Provenance and documentation gaps.** final_report L152 cites `docs/AUDIT.md`, which did not exist. `docs/ai_transcripts/` is missing (CLAUDE.md rule 8). `results/credit.json` is stamped `git_hash` 5a69819 but was produced from the uncommitted tree that became 5cb0f31, with no dirty flag. The Moody's Baa1 rating comes from a February 2025 news report. `capex_guidance_2026` is 15,500, but the Q1-26 release p.3 says "approximately $4.2 billion" (= 15,750), and growth "$3.4 billion" (= 12,750 against the csv note's 12,600).

**F15 — low — Small reconciliation gaps.** `time_deposits` 31-Dec-25 is 219.42 in the audited statements (p.195) but 224.98 in the interim comparative (p.8), presumably a reclassification. `group_ebitda` Q2-26 (3,900, a rounded headline) can now be pinned from the interim: 7,515.59 - 3,615 = 3,900.6; corporate H1-26 741.99 = 619 + 123 checks.

**PLACEHOLDER and literals: fine.** The four PLACEHOLDER rows (`capex_ladder_base_annual`, `pi_expected_inflation`, `cash_floor_c_min`, `repay_share_phi`) are never read, and `tests/test_credit.py` enforces it. No financial literals in `src/`. Two cosmetic ones: `credit_xlsx.py:224` hardcodes "3.0x" in a sheet label; `collar.analytic_leg` uses r = 0.0 (diagnostic only).

**Claims not supported:** final_report L7 "outages largest single risk" (F5); README/decisions "H1-26 pending" (F2); "Pass-through cannot be estimated from the filings" (F1); final_report L141 "CIs on every simulation estimate" (F8); draft "rule-of-three 3/n" (F6); README "no new-capacity EBITDA is conservative" without Phosphate 3 (F3); memo "Q2-26 DAP output fell 28% during the Hormuz closure" while the release blames "sulfur supply and logistics" and group EBITDA rose 3%; README v0.1 "quarterly covenant-style test" has hit counts identical to the annual test (661 and 1,449), so it adds nothing; memo liquidity 25,253 with no RCF expiry (F4).

**The result a skeptical MD challenges first.** "P(max L > 3.0x) at guidance is 46-57%, and even zero capex is 'infeasible' at 5%", for a Baa1, 1.3-1.4x-levered, 63.8%-PIF-owned miner. The first question: "You assume 15.5bn a year for five years earning nothing, from FY25 prices 16-19% below today, with a DAP sensitivity 5x what the auditors print, while they spent 7.0bn in FY25 and 3.8bn in H1-26. Why should I believe 50%?" Pre-empt it with one reconciliation slide: deterministic L2030 at guidance of 2.45x; actual capex run-rate against guidance; the H1-26 re-anchor at 1.38x; the Note 46.1.3 sensitivities; and results under those inputs beside the stress case.

**Improvements ranked by value per hour.**
1. (1-2 h) Add the Note 46.1.3 sensitivities and H1-26 interim rows; re-anchor at 30-Jun-26 and calibrate per-segment exposure to the disclosed 10% sensitivities.
2. (1-2 h) Capex realism and liquidity: cases at the FY25 actual and H1-26 run-rate, a Phosphate 3 EBITDA ramp, and a time-varying liquidity cap with the RCF ending December 2027.
3. (about 30 min) Statistics and claims hygiene: rule-of-three with k/(n/2), pair-bootstrap CIs for quantiles and VRFs, "infeasible" restated as "at the limit", and the "largest risk", "AUDIT.md" and "H1-26 pending" text removed; regenerate documents.

**Input-row checks.** PDF page = page of the named file. "Not in source/" means the cited release (Q4/FY25 SAR, Q3-25) is not in the repo; another filing in `source/` was used where it carries the same figure.

| Key | Period | Cited page | CSV | Found | Verdict |
|---|---|---|---|---|---|
| al_ebitda / al_sales / al_production_kmt | Q2-26, Q1-26, Q2-25 | rel_q2_26 p2 | 1539/1009/656; 3794/2771/2550; 242/248/247 | same | match |
| al_realized_usd_t / al_cost_per_t_usd | Q2-26, Q1-26, Q2-25 | rel_q2_26 p2 | 3915/3282/2600; 2162/2220/2233 | same | match (Q2-25 2,701 conflict in Q3-25 release noted in csv) |
| alumina realized / cost / production | Q2-26, Q1-26 (Q2-25 realized) | rel_q2_26 p2 | 315/315/393; 355/285; 433/466 | same | match |
| phosphate_ebitda / phosphate_sales / dap_production / dap_realized | Q2-26, Q1-26, Q2-25 | rel_q2_26 p1 | 1230/1798/2418; 5119/3971/5183; 1230/1713/1705; 863/666/677 | same | match |
| ammonia production / realized | Q2-26, Q1-26 | p1/p2 | 267/675; 754/529 | same | match |
| bmnm_ebitda / bmnm_sales / gold production / realized / AISC | Q2-26, Q1-26, Q2-25 | rel_q2_26 p2 | 1254/1427/860; 1962/1884/1461; 118/105/108; 4413/4775/3316; 1236/1052 | same | match |
| group_ebitda | Q2-26 | rel_q2_26 p1 | 3900 | "SAR3.9bn"; interim implies 3,900.6 | match (rounded) |
| dap / al / gold guidance | FY26 | p2/p3/p3 | 6000-6500; 950-1020; 470-515 | same | match |
| group_ebitda | Q1-26 | rel_q1_26 p1 | 964 USD m | "$964M" | match |
| reported_nd_ebitda; target low/high | Q1-26 | rel_q1_26 p1 | 1.2; 2.0/3.0 | "1.2x", "2-3x" | match |
| al production / realized / cost | Q1-25 | rel_q1_26 p2 | 249/2716/2561 | same | match |
| total_borrowings, lease_liabilities, cash, time_deposits | 31-Dec-25 | IR p195 | 32,429.42; 1,414.85; 10,583.55; 219.42 | same | match (interim comparative TD 224.98) |
| interest_expense_borrowings | FY25 | IR p195 | 1,845.43 | 1,845,430,234 | match |
| undrawn_facilities / rcf_undrawn | 31-Dec-25 | p195/p183 | 14,450 / 11,250 | same | match (RCF expires Dec-2027, F4) |
| reported_nd_ebitda | FY25 | IR p14 | 1.3 | "1.3x" | match |
| debt_maturity_principal | 2026-2031+ | IR p183 (35.10) | 2807.08 / 2631.61 / 3147.43 / 4323.25 / 7622.71 / 11996.75 | same | match |
| debt_principal_total; sukuk_fixed_principal | 31-Dec-25 | IR p181 | 32,528.83; 5,663.64 | same | match |
| debt_ccy_usd_m (8 rows + total) | 31-Dec-25 | IR p183 (35.11) | 1422.15 ... 8674.36 | same; raw-mode text aligned | match |
| fixed / variable rate borrowings; swaps | 31-Dec-25 | IR p192 | 9,643.64; 22,885.19; none | same | match |
| covenants_disclosed | FY25 | IR p184 | no levels | 35.13 wording | match |
| pif_stake | 31-Dec-25 | IR p174 | 0.6378 | "63.78%" | match |
| profit_before_zakat_tax_severance | FY25 | IR p128 (image-only) | 10,030.11 | p150/p171: 10,030,111,809 | match (wrong page; cited page has no text) |
| income_tax_credit / severance_fees | FY25 | p128 (image) | 129.14 / 1,258.03 | p170 | match (page) |
| zakat_expense | FY25 | p128 (image) | 373.24 | p188: 485.60 - 112.36 | match (one-off inside, F12) |
| finance_cost / finance_income | FY25 | p128 (image) | 2,172.48 / 636.01 | p156 / p155 | match (page) |
| da_mine / da_ppe / da_rou / da_intangibles | FY25 | p131 (image) | 965.22 / 3,161.59 / 341.30 / 30.07 | notes p155-165 | match; sum 4,498.19 = segment D&A p150 |
| capex_ppe / capex_intangibles | FY25 | p131 (image) | 595.72 / 9.66 | Note 17 p160 / Note 20 p165 | match |
| capex_mine_properties / capex_cwip | FY25 | p131 (image) | 775.07 / 5,527.44 | not in text; accrual additions 847.08 / 6,383.24 | could not locate (likely cash basis); total consistent with IR p16 "7.0 billion" |
| jv_investment / dividends_to_nci | FY25 | p131 (image) | 3,666.49 / 716.25 | p167 / p180, p190 | match |
| dividends_to_shareholders | FY25 | p131 (image) | 0 | - | could not locate |
| FY25 segment EBITDA, sales; al FY24 | FY25/FY24 | Q4 release (not in source/) | 3842/9683/4074/16159; 10988/20773/6286; 2950/10057 | FS p150 identical | match via FS |
| Q4-25 segment rows (12) | Q4-25 | Q4 release (not in source/) | 1617, 2194, 1520, 2924, 2139, 258, 2809, 2040, 1754, 705, 133, 4213 | rel_q1_26 p2 Q4 column x 3.75: 1616, 2194, 1519, 2925, 2141, 258, 2809, 2040, 1754, 705, 133, 4213 | match within rounding |
| Q1-25 derived al_ebitda / group_ebitda | Q1-25 | derived | 814 / 3469 | 217 x 3.75 = 814; interim H1-25 7,254 = 3469 + 3785 | match |
| Q3-25 rows, FY25 volumes, realized and alumina rows, al_sales_volume, Q3-25 ND 1.5x | Q3-25/FY25 | Q3-25 or Q4 release (not in source/) | various | - | could not locate (quarterly sums tie to FY within 1-2) |
| capex_guidance_2026 | FY26 | Q4 release (not in source/) | 15,500 | rel_q1_26 p3: "approximately $4.2 billion" = 15,750 | approximate (1.6% gap) |
| Derived: tau_eff, da_total, capex_total_fy25, effective_interest_rate, fixed_rate_share, corporate_ebitda | - | - | - | arithmetic re-checked | match |
