LONG OVERNIGHT QUEUE. Same branch credit-core, same hard rules: work only here; never push, tag, switch branches, reset, or delete; inputs only from inputs/ and the two source CSVs; no literals in src/ (settings go in assumptions.csv as ANALYST); PLACEHOLDER rows never feed a published number; commit only with pytest green; if an item fails 3 times, log it and move on. Keep pytest under 2 minutes; heavy runs go in scripts/run_all.py --full.

FIRST: write this entire message verbatim to docs/OVERNIGHT_QUEUE.md and commit it. Before starting EACH item, re-read docs/OVERNIGHT_QUEUE.md (compaction may drop context). Mark each item [x] in that file when committed.

Every item must ship: code, tests that check correctness against an analytic value or a known identity (not just "runs"), one figure or table, a results/credit.json entry, and a decisions.md entry. Where you approximate, say so in the item's report line. Report numbers as functions of capex (a grid), never at a single held-flat capex path, unless labeled "assumption".

Q1 Housekeeping. Funding cap: cumulative is correct (liquidity is a stock). Update CLAUDE.md: "Phase 1b done (v0.1); credit-core Tiers 1-3 on branch credit-core, ahead of plan order by owner decision." Add .claude/ to .gitignore. Commit the uncommitted results files.

Q2 Tail metrics on Tier 2 paths, per capex grid point: breach curve P(max_t L_t > x), x in [2,5]; covenant level q95 of max_t L_t; Expected Shortfall of L_2030 at 95%; cash-flow-at-risk (5th percentile of cumulative FCF); reverse stress test (smallest uniform EBITDA haircut that hits 3.0x by 2030 at each capex). Tests: ES >= VaR; breach curve non-increasing in x; reverse stress at zero capex matches deterministic bisection.

Q3 Corporate cost: alternative model that resamples empirical quarterly corporate gaps (segment sum minus group) into annual values (L11 empirical resampling). Compare breach probability vs the fixed-gap model with a paired CI.

Q4 Importance sampling for P(max L > 3.0) at a capex grid point where crude p < 5%: mean-shift the standard normals toward breach, weight by likelihood ratio. Tests: IS and crude estimates agree within combined CI at 200k crude paths; report SE ratio at equal n.

Q5 OU alternative price model on real log prices. Fetch CPI (FRED CPIAUCSL) with Python requests, commit the snapshot; run_all never fetches. AR(1) fit, Kendall bias correction phi_c = phi_hat + (1+3 phi_hat)/n, ADF p-value, half-life with bootstrap CI (seed 42). Breach curves GBM vs OU side by side as model risk (L12). Tests: sigma=0 OU converges to theta; long-run variance of x within 4 SE of sigma^2/(2 kappa).

Q6 Rolling-origin backtest (proposal promise): refit GBM and OU on trailing 10-year windows each month, forecast 12 months ahead, coverage of realized prices inside simulated P5-P95 (target 90%) for Al, DAP, gold. Also a 2020-22 window fit only on pre-2020 data. Table + chart.

Q7 Aluminium collar policy, priced correctly. Black-76 (IEOR 221 M8, BSM with q = r): F0 = current spot (state: no forward data), sigma = historical annualized (state: no implied vol data), r = effective_interest_rate. Floor at 90% of F0; solve the call strike so put premium = call premium (zero-cost collar, M5 p.14). Hedge ratios {0, 25, 50, 75%} of Al production, rolled annually. Simulate breaches under the real-world measure, price under risk-neutral (state P vs Q). Report paired difference in P(max L > 3.0) vs no hedge with CRN CIs, expected hedge P&L under P, and the upside given up. Tests: premiums equal within 1e-8; put-call parity holds; Black-76 price equals a risk-neutral MC price within 3 SE; ratio 0 reproduces no-hedge exactly.

Q8 Asian (average-price) collar variant (M9): MC pricing with a geometric-average control variate (closed form) (M10). Tests: geometric closed form vs MC within 3 SE; control variate reduces SE; arithmetic price between geometric and European bounds as appropriate.

Q9 Capex deferral policy: trigger in {2.0, 2.25, 2.5}x, defer fraction in {0.2, 0.3, 0.5}, deferred capex returns EBITDA at ROIC in {0, 5, 10, 15%} starting 2 years after spend (ANALYST grid, not a forecast). Report breach reduction vs expected EBITDA forgone, paired CRN CIs. Tests: defer fraction 0 = no policy exactly; ROIC 0 means deferral has no EBITDA cost.

Q10 Disruption module: compound Poisson export outages on Al and DAP volumes, scenario grid lambda in {0, 0.1, 0.25, 0.5}/yr, mean duration in {1, 3, 6} months, haircut in {0.25, 0.5}; exponential vs triangular durations (proposal promise). Exponential draws use scale = mean (numpy scale = 1/rate). Log "historical event citations TODO (Salman)". Tests: lambda = 0 reproduces base exactly; simulated outage count mean within 3 SE of lambda*T.

Q11 Floating-rate risk: Vasicek fitted to FRED SOFR (if history < 5 years, also fit effective fed funds DFF and state the proxy); stochastic rate on the floating share (fixed_rate_share from inputs). Policy: swap X% in {0, 25, 50%} of floating to fixed at the Vasicek-implied 5-year swap rate (IEOR 221 M4). Flag: Ma'aden debt is mostly SAR (SAIBOR), so SOFR is a proxy. Tests: Vasicek sigma=0 path is deterministic mean reversion; swap at 0% reproduces base.

Q12 Policy optimization (174 L13-L15): build 12-30 configs (hedge ratio × deferral rule × swap share) on common draws. Objective: minimize expected cost (hedge cost under P + EBITDA forgone + extra fixed interest) s.t. P(max L > 3.0) <= 5%. Run subset selection (>= 10 reps, add 10 at a time) and the KN fully sequential procedure (L15 slides 13-14 formulas, delta = 1 percentage point practical significance). Capex frontier s* = largest capex meeting the constraint, by SAA, validated on a fresh seed stream with an n-doubling check. Tests: KN on two configs with known identical means keeps both within tolerance; frontier monotone in policy strength.

Q13 One variance-reduction summary table across all estimators: antithetic, CRN, control variate, importance sampling: SE with vs without at equal n.

Q14 Excel: add Policies and Frontier sheets (values from Python, labeled) to results/maaden_credit_model.xlsx; keep the formula sheets unchanged.

Q15 Docs: (a) docs/draft_report.md as full DRAFT prose in the course draft-report structure (problem/motivation, analytic methods, simulation algorithms, primary results and impact, further work), every number cited by its credit.json key path; (b) docs/slides_outline.md, 8 slides, one claim + one figure each; (c) update docs/interview_qa.md with Q2-Q12 results; (d) fill all 19 decisions.md headings; (e) README "What's built" table by item with status.

Q16 FINAL_OVERNIGHT_REPORT.md: for each Q item, what was built, the commit hash, tests, headline result with CI, every approximation and assumption, anything unverified, and what Salman must decide. Do not tag. Then stop.

---

## Status (added by the agent; the queue text above is verbatim)

- [x] Q1
- [x] Q2
- [x] Q3
- [x] Q4
- [ ] Q5
- [ ] Q6
- [ ] Q7
- [ ] Q8
- [ ] Q9
- [ ] Q10
- [ ] Q11
- [ ] Q12
- [ ] Q13
- [ ] Q14
- [ ] Q15
- [ ] Q16
