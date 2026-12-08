# Slides outline (DRAFT)

9 slides, one claim and one figure each. Built by `scripts/build_slides.py` into `slides/presentation.pptx`. Numbers carry their credit.json key path; slide figures are at pass-through 1.0 unless named.

## 1. The question

- Claim: How much constant capex can Ma'aden carry to 2030 before net debt / EBITDA passes 3.0x?
- Figure: `results/figures/credit_breakeven.png`
- Support: Leverage at 31-Dec-25 1.34x; flat-EBITDA breakeven 17.1bn a year.
- Keys: `metrics.leverage`, `breakeven[1].breakeven_capex`

## 2. Flat EBITDA hides the risk

- Claim: Deterministic breakevens look comfortable; price paths do not.
- Figure: `results/figures/credit_mc_breach_vs_capex.png`
- Support: P(max L > 3.0x) at 15.5bn a year, pass-through 0.50 / 0.75 / 1.00: 46.5% / 52.7% / 56.6%.
- Keys: `passthrough.by_beta["0.50"].headline[2].any_year`, `passthrough.by_beta["0.75"].headline[2].any_year`, `passthrough.by_beta["1.00"].headline[2].any_year`

## 3. Costs decide the answer

- Claim: Zero-capex breach goes from about 5% to near zero as pass-through falls from 1.0 to 0.5.
- Figure: `results/figures/credit_passthrough.png`
- Support: Zero-capex P(max L > 3.0x), 0.50 / 0.75 / 1.00: 0.00% / 0.29% / 5.22%.
- Keys: `passthrough.by_beta["0.50"].zero_capex.high`, `passthrough.by_beta["0.75"].zero_capex.high`, `passthrough.by_beta["1.00"].zero_capex.high`

## 4. The data cannot pick a pass-through

- Claim: Six quarters give intervals that contain both 0.5 and 1.0.
- Figure: `results/figures/credit_passthrough_regression.png`
- Support: Aluminium 0.651 (-0.324 to 1.63); phosphate 1.52 (-2.13 to 5.17). FY25 sensitivity note implies phosphate 0.166, aluminium 0.916, gold 1 (phosphate figure covers only part of segment revenue; decision 58).
- Keys: `passthrough_regression.segments`, `passthrough.sensitivity.filing_note_46_1_3.beta_by_segment`

## 5. Collars buy little

- Claim: A 75% aluminium collar moves the frontier by a few hundred million at most.
- Figure: `results/figures/q12_frontier.png`
- Support: Frontier at 5%, no policy vs 75% collar, 0.50 / 0.75 / 1.00: 9.2bn / 4.9bn / infeasible vs 9.5bn / 5.3bn / 0.5bn. At 1.00, infeasible is a knife-edge: zero-capex breach is 5.05% (5.02% to 5.08%) on 2M paths, 0.05 points over 5%; floored segment EBITDA gives 0.5bn.
- Keys: `overnight["q12_optimize__beta0.50"].frontier[0]["gbm_0.05"]`, `overnight["q12_optimize__beta0.75"].frontier[0]["gbm_0.05"]`, `overnight.q12_optimize.frontier[0]["gbm_0.05"]`, `joint_confidence.zero_capex_beta_1_pooled_1m.constant_rate`, `passthrough.sensitivity.segment_ebitda_floor.by_beta["1.00"].frontier.high["0.05"]`

## 6. Deferral trades EBITDA for headroom

- Claim: Deferral cuts breach most at high capex and leaves a backlog past 2030.
- Figure: `results/figures/q9_deferral.png`
- Support: Defer 50% above 2.0x at 16bn, change in breach 0.50 / 0.75 / 1.00: -19.97 pts / -9.73 pts / -5.27 pts.
- Keys: `overnight["q9_deferral__beta0.50"].rows[298].diff`, `overnight["q9_deferral__beta0.75"].rows[298].diff`, `overnight.q9_deferral.rows[298].diff`

## 7. Outages: material at the historical rate, severe as a stress

- Claim: At the rate history supports, year-long outages add several points at 16bn; one every two years is a stress scenario.
- Figure: `results/figures/q10_disruption.png`
- Support: 16bn, 12-month mean, 50% haircut, 0.50 / 0.75 / 1.00. History rate 0.067 a year: +10.28 pts / +7.34 pts / +5.23 pts. Stress, 0.5 a year: +41.24 pts / +32.84 pts / +25.99 pts.
- Keys: `overnight["q10_disruption__beta0.50"].history_rows[92].diff`, `overnight["q10_disruption__beta0.75"].history_rows[92].diff`, `overnight.q10_disruption.history_rows[92].diff`, `overnight["q10_disruption__beta0.50"].rows[560].diff`, `overnight["q10_disruption__beta0.75"].rows[560].diff`, `overnight.q10_disruption.rows[560].diff`

## 8. Calibration and price model move the answer as much as policy

- Claim: Annual-scale volatility and correlation lower the frontier; the base understates joint downside, as the backtest shows.
- Figure: `results/figures/q5_ou_vs_gbm.png`
- Support: 5% frontier at pass-through 0.75: monthly calibration 4.9bn, annual-scale 0.9bn, mean-reverting 9.1bn. DAP band coverage 77.0% vs 90% target.
- Keys: `overnight["q12_optimize__beta0.75"].frontier[0]`, `overnight["q12_optimize__annual_beta0.75"].frontier[0]`, `overnight.q6_backtest.rolling.dap.full.gbm`

## 9. What a lender needs to know

- Claim: Which pass-through is Ma'aden's? The frontier moves by billions with it, more than any policy moves it.
- Figure: `results/figures/credit_frontier_by_passthrough.png`
- Support: Frontier at 5%, monthly to annual-scale calibration, 0.50 / 0.75 / 1.00: 6.8bn to 9.2bn / 0.9bn to 4.9bn / infeasible to infeasible. Frontier at 10%, no policy, 0.50 / 0.75 / 1.00: 10.4bn / 6.7bn / 2.7bn; Note 46.1.3 case 11.2bn; guidance 15.5bn. At 1.00, infeasible is a knife-edge: zero-capex breach is 5.05% (5.02% to 5.08%) on 2M paths, 0.05 points over 5%; floored segment EBITDA gives 0.5bn. At FY25 actual capex (6.9bn) breach is 0.7% / 10.6% / 22.6%.
- Keys: `overnight["q12_optimize__beta0.50"].frontier[0]["gbm_0.1"]`, `overnight["q12_optimize__beta0.75"].frontier[0]["gbm_0.1"]`, `overnight.q12_optimize.frontier[0]["gbm_0.1"]`, `joint_confidence.zero_capex_beta_1_pooled_1m.constant_rate`, `passthrough.sensitivity.segment_ebitda_floor.by_beta["1.00"].frontier.high["0.05"]`, `overnight.q12_optimize__filing.frontier[0]["gbm_0.1"]`, `passthrough.named_capex.by_beta["0.50"].ramp_off.fy25_actual.any_year_high`, `passthrough.named_capex.by_beta["0.75"].ramp_off.fy25_actual.any_year_high`, `passthrough.named_capex.by_beta["1.00"].ramp_off.fy25_actual.any_year_high`
