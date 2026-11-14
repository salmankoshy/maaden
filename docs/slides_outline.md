# Slides outline (DRAFT)

Eight slides, one claim and one figure each. Numbers carry their credit.json key path.

## 1. The question

- Claim: How much flat capex can Ma'aden carry to 2030 before net debt / EBITDA passes 3.0x?
- Figure: `results/figures/credit_breakeven.png`
- Support: Leverage at 31-Dec-25 1.34x [`metrics.leverage`].

## 2. Flat EBITDA hides the risk

- Claim: Deterministic breakevens look comfortable; price paths do not.
- Figure: `results/figures/credit_mc_breach_vs_capex.png`
- Support: P(max L > 3.0x) at a constant capex equal to 2026 guidance (grid point, not a forecast) 56.57% [`stochastic.headline[2].any_year.p`].

## 3. Zero capex already sits at the 5% limit

- Claim: Without a policy, the 5% frontier is infeasible; DAP volatility through fixed costs drives it.
- Figure: `results/figures/q12_frontier.png`
- Support: 1M-path zero-capex breach 5.04% [`overnight.q12_optimize.zero_capex_no_policy_large_sample[0].constant_rate.p`]; with DAP sigma zero 0.00% [`overnight.q12_optimize.zero_capex_breach_by_volatility_source.dap_sigma_zero.p`].

## 4. Collars buy a few hundred million

- Claim: A 75% aluminium collar makes 5% feasible only at low capex.
- Figure: `results/figures/q7_collar.png`
- Support: Frontier at 5% with a 75% collar SAR 494m [`overnight.q12_optimize.frontier[12]["gbm_0.05"]`].

## 5. Deferral trades EBITDA for headroom

- Claim: Deferral cuts breach most at high capex and leaves a backlog past 2030.
- Figure: `results/figures/q9_deferral.png`
- Support: See overnight.q9_deferral rows by capex.

## 6. Model risk is as large as policy

- Claim: GBM and OU disagree by more than any policy moves the result.
- Figure: `results/figures/q5_ou_vs_gbm.png`
- Support: Zero capex: GBM 5.22% [`overnight.q5_ou.rows[0].p_gbm.p`] vs OU 0.32% [`overnight.q5_ou.rows[0].p_ou_hat.p`].

## 7. The bands are too narrow

- Claim: Rolling 12-month bands cover under the 90% target; 2020-22 broke them.
- Figure: `results/figures/q6_coverage.png`
- Support: DAP GBM coverage 77.02% [`overnight.q6_backtest.rolling.dap.full.gbm.coverage`].

## 8. What to fix next

- Claim: Variable costs and a capex schedule matter more than more hedging.
- Figure: `results/figures/q13_variance_reduction.png`
- Support: Inputs Salman must supply: cost linkage, project schedule, covenants.
