"""Generate README.md from results/credit.json and results/results.json. Numbers are read, never typed."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pct(d):
    if "zero_hit_bound" in d:
        return f"0 of {d['n']:,} (p < {d['zero_hit_bound']:.4f})"
    return f"{d['p']:.4f} [{d['lo']:.4f}, {d['hi']:.4f}]"


def credit_section(c):
    m, b = c["metrics"], c["base"]
    th = b["thresholds"]
    be = {(r["scenario"], r["threshold"]): r for r in c["breakeven"]}
    scen = {"flat": "FY25 EBITDA flat", "minus10": "x0.9", "minus20": "x0.8"}
    rows = "\n".join(
        f"| {label} | {be[(k, th['low'])]['breakeven_capex']:,.0f} | {be[(k, th['high'])]['breakeven_capex']:,.0f} | "
        f"{be[(k, th['high'])]['first_breach_year']} | {be[(k, th['high'])]['breakeven_capex_shock_floating']:,.0f} |"
        for k, label in scen.items())
    mat = "\n".join(f"| {r['year']} | {r['principal']:,.2f} | {100 * r['share']:.1f}% |" for r in c["maturities"])
    flat = be[("flat", th["high"])]
    wall = next(r for r in c["maturities"] if r["year"] == "2030")
    gap = 1 - b["capex_guidance_2026"] / flat["breakeven_capex"]
    gap_5 = 5 * round(100 * gap / 5)  # "about": nearest 5%
    return f"""## Credit core (deterministic, FY25 audited base)

How much capex can Ma'aden carry before leverage crosses its own ceiling? Base: audited balance sheet at 31-Dec-25, FY25 group EBITDA of SAR {b['ebitda']:,.0f}m. SAR m unless stated.

| Metric | Value |
|---|---|
| Net debt, leases excluded (company definition) | {m['net_debt']:,.2f} |
| Net debt / EBITDA | {m['leverage']:.3f}x |
| Net debt / EBITDA incl. leases | {m['leverage_incl_leases']:.3f}x |
| EBITDA fall to reach {th['low']}x / {th['high']}x | {100 * m['ebitda_cushion']['low']:.1f}% / {100 * m['ebitda_cushion']['high']:.1f}% |
| Interest cover, on borrowings interest / on total finance cost | {m['interest_cover_borrowings']:.2f}x / {m['interest_cover_finance_cost']:.2f}x |
| Liquidity (cash + time deposits + undrawn facilities) | {m['liquidity']:,.2f} |
| Floating share of principal | {100 * m['floating_share']:.1f}% |

**Breakeven capex.** Constant annual capex over 2026-2030 at which end-2030 net debt / EBITDA crosses the threshold (SAR m per year). 2026 guidance is {b['capex_guidance_2026']:,.0f}; holding it flat is an assumption.

| EBITDA scenario | Breakeven at {th['low']}x | Breakeven at {th['high']}x | First breach year at {th['high']}x | {th['high']}x with +{b['shock_bp']:.0f} bp on floating share |
|---|---|---|---|---|
{rows}

2026 capex guidance (SAR {b['capex_guidance_2026']:,.0f}m) sits about {gap_5:.0f}% below the {th['high']}x breakeven of SAR {flat['breakeven_capex']:,.0f}m.

**Rate sensitivity.** {100 * m['floating_share']:.1f}% of principal is floating (FS Note 46.1.2 gives fixed-rate borrowings, the sukuk and SIDF loans, directly; an earlier derived figure of 82.6% treated SIDF as floating and is superseded, decisions 53). +{b['shock_bp']:.0f} bp on the floating share costs SAR {m['rate_shock_cost']:,.2f}m a year on today's principal and lowers the flat-EBITDA {th['high']}x breakeven from {flat['breakeven_capex']:,.0f} to {flat['breakeven_capex_shock_floating']:,.0f}. Applied to all debt it would be {flat['breakeven_capex_shock_all_debt']:,.0f}. The company's own +100 bp figure (FS Note 46.1.2) is SAR {c['rate_sensitivity_vs_filing']['31-Dec-25']['filing']:,.2f}m, {100 * c['rate_sensitivity_vs_filing']['31-Dec-25']['filing_over_variable']:.2f}% of year-end variable borrowings and more than 1% of all principal ({c['rate_sensitivity_vs_filing']['31-Dec-25']['all_principal_year_end']:,.2f}); its basis is not stated, so the gap is reported, not reconciled (FY24 shows the same pattern).

**Maturity wall.** {100 * wall['share']:.1f}% of principal falls due in 2030.

| Year | Principal | Share |
|---|---|---|
{mat}

![End-2030 leverage against capex](results/figures/credit_breakeven.png)

Excel version: [results/maaden_credit_model.xlsx](results/maaden_credit_model.xlsx). Formulas not machine-verified in a spreadsheet engine (`docs/decisions.md` section 22).

**Caveats**

- EBITDA is flat at FY25 (or a fixed multiple of it). Not a forecast.
- No EBITDA from new capacity: capex adds debt but earns nothing inside the horizon, although Phosphate 3 Phase 1 is due online by end-2026 (Q2-26 release p.1). This drives breach at high capex more than price risk does (audit F3). A switchable Phosphate 3 ramp with an ASSUMPTION capacity is reported beside the base (decision 59).
- Refinancing is assumed: maturities roll, so gross debt moves with free cash flow only.
- FY25 audited balance sheet. The H1-26 interim is in `source/` but not ingested (leverage on it is about 1.38x by the audit's arithmetic, `docs/AUDIT.md` F2).
- Covenants are undisclosed. {th['high']}x is the top of management's target range, a management ceiling and not a covenant.
"""


def funding_section(c):
    f, s = c["funding_gap"], c["stochastic"]
    scen = {"flat": "FY25 EBITDA flat", "minus10": "x0.9", "minus20": "x0.8"}
    rows = "\n".join(f"| {scen[r['scenario']]} | {r['capex']:,.0f} | {r['first_gap_year']} | {r['leverage_2030']:.2f}x |"
                     for r in f["breakeven"])
    p = {r["capex"]: r["funding_gap"] for r in s["capex_grid"]}
    grid = sorted(p)
    picks = [grid[0], s["breach_curve"]["capex"], grid[-1]]
    prows = "\n".join(f"| {k:,.0f} | {ci(p[k])} |" for k in picks)
    return f"""### Funding gap (cash + time deposits + undrawn facilities)

Funding is capped at today's stock of {f['cap']:,.2f} (SAR m). A funding gap is flagged when the cumulative deficit since 31-Dec-25 exceeds it. The cap is a stock, not an annual allowance, because a facility drawn this year is not available next year. No new facilities are assumed, all cash counts as usable, and maturities are still assumed refinanced. The debt path itself is unchanged; this is a flag.

| EBITDA scenario | Funding-gap breakeven capex (SAR m a year) | First gap year | Leverage at end-2030 |
|---|---|---|---|
{rows}

| Capex (SAR m a year) | P(funding gap by 2030), 95% CI, stochastic paths |
|---|---|
{prows}

Full grid: [results/tables/credit_mc_capex_grid.csv](results/tables/credit_mc_capex_grid.csv). The same model caveats apply as in the stochastic layer below.
"""


def ci(d):
    return f"{100 * d['p']:.1f}% [{100 * d['lo']:.1f}, {100 * d['hi']:.1f}]"


def stochastic_section(c):
    s = c["stochastic"]
    rows = "\n".join(f"| {h['capex_label']} ({h['capex']:,.0f}) | {h['threshold']}x | {ci(h['end_2030'])} | {ci(h['any_year'])} |"
                     for h in s["headline"])
    sig = ", ".join(f"{k} {v:.3f}" for k, v in s["sigma_annual"].items())
    p = s["ebitda_percentiles"]
    return f"""### Stochastic layer (Tier 2)

The same waterfall, run on {s['n_paths']:,} antithetic paths (seed {s['seed']}) with common random numbers across capex. Aluminium, DAP and gold follow correlated zero-drift GBM with annual steps from their FY25 Pink Sheet averages. Annualized sigma: {sig}. Each commodity moves its segment's EBITDA on FY25 production. The table below is at pass-through 1.0 (costs fixed, the stress case); `docs/draft_report.md` shows 0.5, 0.75 and 1.0 side by side, and `results/figures/credit_passthrough.png` the full axis.

| Capex (SAR m a year) | Threshold | P(L_2030 > x), 95% CI | P(max L > x), 95% CI |
|---|---|---|---|
{rows}

These are model outputs under the assumptions below, not forecasts of a breach. Simulated 2030 EBITDA has a median of {p['p50'][-1]:,.0f} and a 5th to 95th percentile range of {p['p5'][-1]:,.0f} to {p['p95'][-1]:,.0f} (SAR m), a far wider range than the deterministic scenarios above.

![Breach probability against capex](results/figures/credit_mc_breach_vs_capex.png)

Breach curve, {s['breach_curve']['label']}: [figure](results/figures/credit_mc_breach_curve.png), [table](results/tables/credit_mc_breach_curve.csv).

**Caveats**

- Zero drift and no mean reversion: price shocks persist, so the spread keeps widening over five years. Unit-root tests do not reject this, but they have low power (`docs/decisions.md` section 25).
- No new-capacity EBITDA in the base: capex adds debt but earns nothing inside the horizon. The Phosphate 3 ramp switch (decision 59) is a sensitivity.
- Pass-through is not estimated: quarterly regressions cannot pin it (`passthrough_regression`), so results span 0.5 to 1.0. FY25 production is held constant, so there is no volume response.
- Refinancing is assumed, as in the deterministic core.
- Sigma is monthly volatility x sqrt(12), which is below the 12-month volatility in the same data (`docs/decisions.md` section 25). Each annual price is one GBM step used as a full-year average.
- DAP returns have fat tails; normality is rejected for DAP but not for aluminium or gold.
- The start point is the FY25 average, not current prices.
"""


def built_section(c):
    """What's built, by item. Status is what the code at this commit does; headline numbers are read from credit.json."""
    o, g = c["overnight"], c["base"]["capex_guidance_2026"]
    q12 = o["q12_optimize"]
    f0 = next(r for r in q12["frontier"] if r["hedge"] == 0 and r["trigger"] is None and r["swap"] == 0)
    fh = next(r for r in q12["frontier"] if r["hedge"] == 0.75 and r["trigger"] is None and r["swap"] == 0)
    feas = lambda v: "infeasible" if v is None else f"SAR {v:,.0f}m"
    pool = c["joint_confidence"]["zero_capex_beta_1_pooled_1m"]["constant_rate"]
    floor5 = c["passthrough"]["sensitivity"]["segment_ebitda_floor"]["by_beta"]["1.00"]["frontier"]["high"]["0.05"]["s_star_ucb"]
    q5 = o["q5_ou"]["rows"][0]
    pt = c["passthrough"]
    z = " / ".join(f"{100 * v['zero_capex']['high']['p']:.2f}%" for v in pt["by_beta"].values())
    rows = [
        ("Tier 1", "Deterministic waterfall, breakevens, funding gap, Excel", "src/credit.py, src/credit_xlsx.py", "built"),
        ("Tier 2", "Correlated GBM, antithetic + CRN, breach vs capex", "src/credit_mc.py", "built"),
        ("Tier 3", "Diagnostics, output analysis, regression sensitivity", "src/credit_analysis.py", "built"),
        ("Q1", "Housekeeping: phase note, .gitignore, results committed", "CLAUDE.md, .gitignore", "done"),
        ("Q2", "Tail metrics, reverse stress", "src/tail.py", "built"),
        ("Q3", "Corporate gap resampling", "src/corporate.py", "built"),
        ("Q4", "Importance sampling", "src/importance.py", "built"),
        ("Q5", f"OU on real prices; zero-capex breach GBM {100 * q5['p_gbm']['p']:.1f}% vs OU {100 * q5['p_ou_hat']['p']:.1f}%", "src/ou.py", "built"),
        ("Q6", "Rolling-origin backtest, 2020-22 window", "src/backtest.py", "built"),
        ("Q7", "Black-76 zero-cost aluminium collar", "src/options.py, src/collar.py", "built"),
        ("Q8", "Asian collar, geometric control variate", "src/options.py", "built"),
        ("Q9", "Capex deferral policy grid", "src/policy_sim.py", "built"),
        ("Q10", "Compound Poisson export outages; grid informed by cited events", "src/disruption.py, inputs/disruption_events.csv", "built"),
        ("Q11", "Vasicek (SOFR proxy) and pay-fixed swap", "src/rates.py", "built"),
        ("Q12", f"KN + subset selection; frontier at 5%: no policy {feas(f0['gbm_0.05'])} (a knife-edge: zero-capex p {100 * pool['p']:.2f}% ({100 * pool['lo']:.2f} to {100 * pool['hi']:.2f}%) pooled over 2M paths; {floor5 / 1e3:.1f}bn with segment EBITDA floored at zero), 75% collar {feas(fh['gbm_0.05'])}", "src/optimize.py", "built"),
        ("Q13", "Variance-reduction summary at equal n", "src/vr_summary.py", "built"),
        ("Q14", "Excel Policies and Frontier value sheets", "src/credit_xlsx.py", "built"),
        ("Q15", "Draft report, slides outline, interview Q&A, decisions", "scripts/build_*.py, docs/", "draft"),
        ("Pass-through", f"Cost pass-through axis {pt['grid'][0]:g}-{pt['grid'][-1]:g}; zero-capex breach {z} at {', '.join(f'{float(b):.2f}' for b in pt['by_beta'])}; regression finding", "src/passthrough.py, src/credit_passthrough.py", "built"),
        ("Debt", "Currency split (Note 35.11), floating share from Note 46.1.2", "src/credit.py", "built"),
        ("Final", "Final report, credit memo, video script, slides", "scripts/build_final_docs.py, scripts/build_slides.py", "draft; prose to be rewritten by the owner"),
    ]
    body = "\n".join(f"| {a} | {b} | `{m}` | {st} |" for a, b, m, st in rows)
    return f"""## What's built

Capex is a constant annual amount over 2026-2030 in every item; results are reported across a capex grid, and 2026 guidance is a marker, not a forecast. Cost pass-through (the share of a revenue change that reaches EBITDA) is an axis: results are shown at 0.5, 0.75 and 1.0, where 1.0 means costs are fixed (a stress). Overnight items (Q2-Q13) are recomputed by `python scripts/run_all.py --full` at those three values; results are under `overnight` in `results/credit.json` (pass-through 1.0 at the plain key, others with a `__beta0.50` / `__beta0.75` suffix).

| Item | What | Code | Status |
|---|---|---|---|
{body}
"""


def main():
    r = json.loads((ROOT / "results" / "results.json").read_text())
    c = json.loads((ROOT / "results" / "credit.json").read_text())
    f, s = r["modes"]["fixed"], r["modes"]["scaled"]
    bt = "\n".join(f"| {b['period']} | {b['predicted']:,.0f} | {b['actual']:,.0f} | {b['error_pct']:+.1f}% |"
                   for b in r["backtest"])
    th = r["thresholds"]
    text = f"""# Ma'aden capex financing stress test

Credit model for Ma'aden. Course project, INDENG 174. Plan: [maaden-build-plan.md](maaden-build-plan.md).

{built_section(c)}
{credit_section(c)}
{funding_section(c)}
{stochastic_section(c)}
## Price-module prototype (v0.1)

A 12-month aluminium price module, built first as a prototype. It has no cash-flow waterfall and is not the credit result above.

### What v0.1 does

- Aluminium price: GBM, zero drift, fit on Pink Sheet monthly prices (sigma = {r['price']['sigma']:.4f}), {r['n_paths']:,} paths with antithetic pairs, 12 monthly steps from {r['anchor_date']}.
- Aluminium EBITDA: unit-cost model (b = {r['calibration']['basis_b']:.4f}, c = {r['calibration']['unit_cost_c_usd_t']:,.0f} USD/t produced), calibrated on H1-26.
- LTM EBITDA from 12 months of history (reported quarters, then model on actual prices) plus simulated months.
- Group EBITDA two ways: `fixed` (non-Al LTM held constant, lower bound on volatility) and `scaled` (Al LTM / Al share, upper bound).
- Net debt held at the 31-Dec-25 audited value, excluding leases ({r['anchors']['net_debt_sar_m']:,.2f} SAR m).
- Quarterly covenant-style test (months 3, 6, 9, 12) at {th['low']}x and {th['high']}x.

### What v0.1 does not do

- No other commodities, no correlation, no OU, no disruptions, no policies.
- No cash-flow waterfall: net debt does not move (no capex, interest, tax, dividends).
- Thresholds are analyst assumptions; covenant levels are not disclosed.
- Net debt anchor is 31-Dec-25; the H1-26 interim is in `source/` but not ingested. The reported-basis leverage divides Dec-25 net debt by LTM-to-Jun-26 EBITDA, a period mismatch.
- The unit-cost model does not back-test well outside H1-26 (below).

### Results (seed {r['seed']}, git {r['git_hash'][:7]})

Current leverage: fixed {r['current_leverage']['fixed']:.3f}x, scaled {r['current_leverage']['scaled']:.3f}x, reported-basis (LTM to Q2-26) {r['current_leverage']['reported_basis_ltm_q2_26']:.3f}x.

| | fixed | scaled |
|---|---|---|
| P(breach {th['low']}x), quarterly test (95% CI) | {pct(f['breach_quarterly_test']['low'])} | {pct(s['breach_quarterly_test']['low'])} |
| P(breach {th['high']}x), quarterly test | {pct(f['breach_quarterly_test']['high'])} | {pct(s['breach_quarterly_test']['high'])} |
| P(breach {th['low']}x), annual test | {pct(f['breach_annual_test']['low'])} | {pct(s['breach_annual_test']['low'])} |
| P95 leverage, month 12 | {f['leverage_month12_percentiles']['95.0']:.3f}x | {s['leverage_month12_percentiles']['95.0']:.3f}x |
| Median leverage, month 12 | {f['leverage_month12_percentiles']['50.0']:.3f}x | {s['leverage_month12_percentiles']['50.0']:.3f}x |

![month-12 leverage](results/figures/v01_hist.png)

Margin back-test (model at period-average Pink Sheet price, Q = production, SAR m):

| Period | Predicted | Actual | Error |
|---|---|---|---|
{bt}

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
"""
    (ROOT / "README.md").write_text(text, encoding="utf-8", newline="\n")
    print("wrote README.md")


if __name__ == "__main__":
    main()
