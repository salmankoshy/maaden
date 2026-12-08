"""Generate docs/final_report_generated.md (key-cited source for the hand-edited docs/final_report.md), docs/credit_memo.md and docs/video_script.md from results/credit.json and
inputs/assumptions.csv. Numbers are read, never typed. The report cites key paths inline like the draft; the memo uses
numbered footnotes so it stays two pages; the video script speaks rounded numbers and lists its keys in a table after
the script. Prose is a first draft: sections marked REWRITE are for the owner to put in their own words."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_draft_report as dr  # noqa: E402
from build_draft_report import BETAS, bb, btable, fmt  # noqa: E402
from src.inputs import Assumptions  # noqa: E402

REWRITE = "_REWRITE: first draft written from the repo record; put this in your own words before submission._"


class Src:
    """Inputs read from assumptions.csv, cited as `assumptions.csv: key (period)`."""

    def __init__(self):
        self.a = Assumptions()

    def __call__(self, key, period="", kind="raw"):
        v = self.a.str(key, period) if kind == "raw" else self.a.num(key, period)
        text = v if kind == "raw" else fmt(v, kind)
        return f"{text} [`assumptions.csv: {key}{f' ({period})' if period else ''}`]"

    def v(self, key, period=""):
        return self.a.num(key, period)


class Notes:
    """Numbered footnotes for the memo: ref(path, kind) -> 'value[^k]'."""

    def __init__(self, c):
        self.c, self.paths = c, []

    def __call__(self, path, kind="num"):
        self.paths.append(path)
        return f"{fmt(dr.resolve(self.c, path), kind)}[^{len(self.paths)}]"

    def ci(self, path, kind="pct", mean="p"):
        d = dr.resolve(self.c, path)
        self.paths.append(path)
        return f"{fmt(d[mean], kind)} ({fmt(d['lo'], kind)} to {fmt(d['hi'], kind)})[^{len(self.paths)}]"

    def block(self):
        return "\n".join(f"[^{i}]: `{p}`" for i, p in enumerate(self.paths, 1))


def results_tables(k):
    n, g = k.n, k.g
    t1 = btable([
        ("P(max L > 3.0x), zero capex", lambda b: n.cic(f"{bb(b)}.zero_capex.high")),
        ("P(max L > 2.5x), zero capex", lambda b: n.cic(f"{bb(b)}.zero_capex.low")),
        (f"P(max L > 3.0x), {g / 1e3:.1f}bn a year (marker)", lambda b: n.cic(k.hl(b))),
        ("Frontier, 5% limit, Tier 2 grid (UCB to LCB)", lambda b: k.frontier_range(b, "0.05")),
        ("Frontier, 10% limit, Tier 2 grid", lambda b: k.frontier_range(b, "0.1")),
        ("Frontier, 5%, Q12, no policy", lambda b: n(k.q12(b) + '["gbm_0.05"]', "bn")),
        ("Frontier, 5%, Q12, 75% collar", lambda b: n(k.q12(b, hedge=0.75) + '["gbm_0.05"]', "bn")),
        ("Frontier, 5%, Q12, 75% collar + defer 50% above 2.0x", lambda b: n(k.q12(b, hedge=0.75, trigger=2.0, defer=0.5) + '["gbm_0.05"]', "bn")),
        ("Frontier, 10%, Q12, no policy", lambda b: n(k.q12(b) + '["gbm_0.1"]', "bn")),
        ("Share of paths with 2030 EBITDA <= 0", lambda b: n.cic(f"{bb(b)}.share_paths_ebitda_nonpositive")),
    ], "Breach and frontier")
    t2 = btable([
        (f"75% collar, {g / 1e3:.1f}bn", lambda b: n.cic(k.q7(b, g), "pts", "diff")),
        ("Defer 50% above 2.0x, 16bn", lambda b: n.cic(k.q9(b), "pts", "diff")),
        ("Outages at the history rate (0.0667/yr), 12-month mean, 50% haircut, 16bn", lambda b: n.cic(k.q10h(b), "pts", "diff")),
        ("Stress: outages 0.5/yr, 12-month mean, 50% haircut, 16bn", lambda b: n.cic(k.q10(b), "pts", "diff")),
        ("Outages 0.5/yr, 6-month mean, 50% haircut, 16bn", lambda b: n.cic(k.q10(b, months=6.0), "pts", "diff")),
        ("Outages 0.1/yr, 1-month mean, 25% haircut, 16bn", lambda b: n.cic(k.q10(b, lam=0.1, months=1.0, haircut=0.25), "pts", "diff")),
        ("Floating rates vs constant, 16bn", lambda b: n.cic(f"{k.q11(b)}.vs_constant", "pts", "diff")),
        (f"OU minus GBM, {g / 1e3:.1f}bn", lambda b: n.cic(f"{k.q5(b, g)}.diff_hat", "pts", "diff")),
        ("OU minus GBM, zero capex", lambda b: n.cic(f"{k.q5(b, 0.0)}.diff_hat", "pts", "diff")),
    ], "Change in P(max L > 3.0x), paired")
    return t1, t2


def filing_rows(n):
    f = "passthrough.sensitivity.filing_note_46_1_3"
    names = {"aluminum": "Aluminium", "dap": "Phosphate", "gold": "Gold (BMNM revenue)"}
    return "\n".join(f"| {names[s]} | {n(f'{f}.filing_10pct_sar_m.{s}')} | {n(f'{f}.beta_by_segment.{s}')} | {n(f'{f}.beta_vs_model_slope.{s}')} |"
                     for s in ("aluminum", "dap", "gold"))


def rate_text(n):
    r = 'rate_sensitivity_vs_filing["31-Dec-25"]'
    r24 = 'rate_sensitivity_vs_filing["31-Dec-24"]'
    return (f"The model's +100bp cost is {n(f'{r}.model_variable_year_end', 'sar')} a year: 1% on year-end variable-rate borrowings. "
            f"The company's figure (Note 46.1.2) is {n(f'{r}.filing', 'sar')}, a gap of {n(f'{r}.gap_vs_model', 'sar')}. "
            f"No year-end balance reproduces it: it is {n(f'{r}.filing_over_variable', 'pct')} of variable borrowings and "
            f"{n(f'{r}.filing_over_principal', 'pct')} of all principal, so even treating every riyal of debt as floating "
            f"({n(f'{r}.all_principal_year_end', 'sar')}) falls short. FY24 shows the same pattern: {n(f'{r24}.filing', 'sar')} against "
            f"{n(f'{r24}.model_variable_year_end', 'sar')} on variable and {n(f'{r24}.all_principal_year_end', 'sar')} on all principal. "
            "The note does not give its basis; it must include something beyond year-end borrowing principal, for example "
            "balances drawn during the year or financing costs that are capitalised, but that is a reading, not a fact from "
            "the filing. For a lender the company's figure is the more conservative one: the all-debt shock in the Tier 1 "
            f"table, {n(n.find('breakeven', scenario='flat', threshold=3.0) + '.breakeven_capex_shock_all_debt', 'bn')} against "
            f"{n(n.find('breakeven', scenario='flat', threshold=3.0) + '.breakeven_capex_shock_floating', 'bn')} with the floating share, "
            "brackets it.")


def promises(c, k):
    n = k.n
    o = "overnight"
    diag = "input_diagnostics"
    oa = "output_analysis.pilot"
    sel = f"{o}.q12_optimize.selection_guidance"
    rows = [
        ("Backtest coverage of simulated bands", "Q6 rolling-origin, 12-month P5-P95 bands",
         f"Built. Below the 90% target: aluminium {n(f'{o}.q6_backtest.rolling.aluminum.full.gbm.coverage', 'pct1')}, DAP {n(f'{o}.q6_backtest.rolling.dap.full.gbm.coverage', 'pct1')}, gold {n(f'{o}.q6_backtest.rolling.gold.full.gbm.coverage', 'pct1')}"),
        ("Goodness of fit: K-S and Lilliefors", "`src/credit_analysis.py` input diagnostics",
         f"Built. Lilliefors p: aluminium {n(f'{diag}.aluminum.lilliefors_p_value')}, DAP {n(f'{diag}.dap.lilliefors_p_value')}, gold {n(f'{diag}.gold.lilliefors_p_value')}. K-S p is reported but unadjusted for estimated parameters, so Lilliefors is the test used"),
        ("Exponential vs triangular outage durations", "Q10",
         f"Built. At 0.5 outages a year, 6-month mean, 50% haircut, 16bn: exponential {n(k.q10('1.00', months=6.0) + '.diff', 'pts')}, triangular {n(k.q10('1.00', months=6.0, law='triangular') + '.diff', 'pts')}"),
        ("Regression sensitivity (metamodel)", "Tier 3, `regression_sensitivity`",
         f"Built. Capped fit R2 {n('regression_sensitivity.capped.r2')} at pass-through 1.0; by pass-through under `regression_sensitivity_by_beta`"),
        ("Subset selection and KN", "Q12",
         f"Built (decision 67). At guidance capex, on breach probability with a 1-point indifference zone, KN keeps configurations {n(f'{sel}.kn_survivors', 'raw')}; subset selection keeps {n(f'{sel}.subset_survivors', 'raw')}"),
        ("Pilot n0 = 100 for sample size", "Tier 3 output analysis",
         f"Built. Pilot n0 {n(f'{oa}.n0')}; paths needed for +/-0.5 pts: {n(f'{oa}.required_paths_antithetic.absolute')} antithetic vs {n(f'{oa}.required_paths_iid.absolute')} iid"),
        ("CIs on every simulation estimate", "all items",
         "Built (decision 61, audit F7 and F8 closed). Proportions and differences use pair-mean CIs; quantiles use a pair bootstrap; backtests use Newey-West; VRFs carry an F interval; zero hits carry the rule-of-three bound over pairs. Frontier levels are bracketed by their UCB/point/LCB values rather than a CI"),
    ]
    out = ["| Promise | Where | Status |", "|---|---|---|"]
    out += [f"| {a} | {b} | {s} |" for a, b, s in rows]
    return "\n".join(out)


def dec1_tables(k):
    """Ramp off/on, named capex cases, H1-26 re-anchor and the 100k-path filing case, with key paths."""
    n, g = k.n, k.g
    pt, sens = "passthrough", "passthrough.sensitivity"
    blocks = [(f"Base, pass-through {b}", bb(b)) for b in BETAS] + [(f"Phosphate 3 ramp on, {b}", f'{pt}.p3_ramp.by_beta["{b}"]') for b in BETAS]
    blocks += [("Note 46.1.3 case, 10k paths", f"{sens}.filing_note_46_1_3.block"), ("Note 46.1.3 case, 100k paths", f"{sens}.filing_note_46_1_3.block_100k"),
               ("Note 46.1.3 case, ramp on", f"{pt}.p3_ramp.filing_note_46_1_3")]
    blocks += [(f"H1-26 re-anchor, {b}", f'{sens}.h1_26_reanchor.by_beta["{b}"]') for b in BETAS]
    out = ["| Case | P(max L > 3.0x), zero capex | P(max L > 3.0x), guidance | Frontier 5% (UCB to LCB) | Frontier 10% |", "|---|---|---|---|---|"]
    for label, blk in blocks:
        hl = n.find(f"{blk}.headline", threshold=3.0, capex=g) + ".any_year"
        out.append(f"| {label} | {n.cic(f'{blk}.zero_capex.high')} | {n.cic(hl)} | {k.frontier_range_at(blk, '0.05')} | {k.frontier_range_at(blk, '0.1')} |")
    nc = f"{pt}.named_capex"
    cases = n.v(f"{nc}.cases")
    names = list(cases) if isinstance(cases, dict) else [c["name"] if isinstance(c, dict) else c for c in cases]
    out += ["", "Named capex cases, P(max L > 3.0x) in any year, ramp off:", "",
            "| Case | Capex | " + " | ".join(f"pass-through {b}" for b in BETAS) + " | Note 46.1.3 case |", "|---|---|---|---|---|---|"]
    for name in names:
        cols = [n.cic(f'{nc}.by_beta["{b}"].ramp_off.{name}.any_year_high') for b in list(BETAS) + ["filing"]]
        out.append(f"| {name} | {n(f'{nc}.by_beta["1.00"].ramp_off.{name}.capex', 'bn')} | " + " | ".join(cols) + " |")
    h1 = f"{sens}.h1_26_reanchor"
    out += ["", f"H1-26 re-anchor: net debt {n(f'{h1}.net_debt', 'sar')} over LTM EBITDA {n(f'{h1}.ltm_ebitda', 'sar')} = {n(f'{h1}.leverage_at_anchor', 'x')} at 30-Jun-26 (interim, unaudited; decision 62). "
            f"Its first step is H2-26 only, so it spends half a year less capex than the FY25-anchored run."]
    q = "overnight.q12_optimize__filing"
    try:
        row = n.find(f"{q}.frontier", hedge=0.0, trigger=None, defer=0.0, swap=0.0)
        out += ["", f"Q12 at the Note 46.1.3 betas ({n(f'{q}.n_paths')} paths, no policy): 5% frontier {n(row + '["gbm_0.05"]', 'bn')}, 10% frontier {n(row + '["gbm_0.1"]', 'bn')} (UCB rule, decision 63)."]
    except KeyError:
        out += ["", "Q12 at the Note 46.1.3 betas: not in this results file (run `scripts/run_all.py --full`)."]
    return "\n".join(out)


def final_report(c):
    k = dr.Keys(c)
    k.checks()
    n, g, o = k.n, k.g, "overnight"
    src = Src()
    t1, t2 = results_tables(k)
    reg = "passthrough_regression.segments"
    q13 = f"{o}.q13_variance_reduction.rows"
    vr_a0 = n.find(q13, technique="antithetic", estimand="P(max L > 3x), capex 0")
    vr_ag = n.find(q13, technique="antithetic", estimand=f"P(max L > 3x), capex {g:.0f}")
    vr_crn = n.find(q13, technique="CRN", estimand=f"P difference, capex {g + 500:.0f} vs {g:.0f}")
    vr_cv = n.find(q13, technique="control variate", estimand="Asian put price, geometric control")
    vol = f"{o}.q12_optimize.zero_capex_breach_by_volatility_source"
    be = n.find("breakeven", scenario="flat", threshold=3.0)
    return f"""# Final report (DRAFT)

DRAFT. Generated by `scripts/build_final_docs.py` from `results/credit.json` and `inputs/assumptions.csv`. Each number carries the key it came from. Sections marked REWRITE are first drafts for the owner to rewrite. The short version is in `docs/credit_memo.md`; the method detail is in `docs/draft_report.md` and `docs/decisions.md`.

## Summary

Ma'aden's leverage at 31-Dec-25 is {n('metrics.leverage', 'x')}. Held flat, FY25 EBITDA would carry a constant {n(f'{be}.breakeven_capex', 'bn')} a year of capex before net debt / EBITDA reaches 3.0x in 2030. Under correlated commodity price paths the capex that keeps the chance of passing 3.0x at or below 5% depends mainly on one input the filings do not give, cost pass-through: the share of a revenue change that reaches EBITDA. At pass-through 1.0 (costs fixed) even zero capex sits at the 5% limit (two 1M-path runs give {n.cic('overnight.q12_optimize.zero_capex_no_policy_large_sample[0].constant_rate')} and {n.cic('overnight.q12_optimize.zero_capex_no_policy_large_sample[1].constant_rate')}), so no capex level meets it with 95% confidence ({k.none_note()}); at 0.75 the frontier is {n(k.q12('0.75') + '["gbm_0.05"]', 'bn')}; at 0.5 it is {n(k.q12('0.50') + '["gbm_0.05"]', 'bn')}. The FY25 commodity sensitivity note (Note 46.1.3) implies pass-through of {n('passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.aluminum')} for aluminium, {n('passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.gold')} for gold and {n('passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.dap')} for phosphate (note figure over 10% of FY25 segment revenue; the phosphate figure covers only part of segment revenue, decision 58); that filing-calibrated case puts the 5% frontier at {k.frontier_range_at('passthrough.sensitivity.filing_note_46_1_3.block', '0.05')}, close to the 0.5 end. 2026 guidance capex held constant, {n('base.capex_guidance_2026', 'bn')}, is above the 10% frontier at every pass-through tested; FY25 actual capex was {src('capex_total_fy25', 'FY25', 'bn')}. Hedging and deferral move the frontier by less than pass-through does. The base calibration uses monthly price changes; estimating volatility and correlation from 12-month changes moves the 0.75 frontier to {n(k.q12a('0.75') + '["gbm_0.05"]', 'bn')}, so the frontier is reported as a range and the monthly base understates joint downside risk. Starting from 2026 spot prices instead of FY25 averages lowers the guidance-capex breach probability, which cuts against the headline. Year-long export outages at the rate the cited history supports (three long disruptions in 45 years) add {n(k.q10h('0.50') + '.diff', 'pts')} to {n(k.q10h('1.00') + '.diff', 'pts')} at 16bn; the once-every-two-years case is a stress scenario.

## Major design decisions

Each has a plain-language reason in `docs/decisions.md`; the section number is given.

- Leverage ceiling, not covenant (sections 7, 21). The FY25 statements do not disclose covenant levels, so 3.0x, the top of management's 2-3x target, is a management ceiling; 2.5x is a second threshold.
- Annual debt waterfall, 2026-2030 (sections 12, 13, 21). Interest on opening debt, tax at the effective rate with a zero floor, NCI dividends, maturities refinanced. Annual steps match how the leverage target is reported.
- Constant capex on a grid (sections 23, 52). There is no project schedule in the filings, so capex is a constant annual amount from 0 to 22bn, and 2026 guidance is a marker.
- Correlated zero-drift GBM (sections 9, 25, 47). Unit-root tests do not reject a random walk; zero nominal drift avoids an unsourced inflation input and is slightly conservative.
- Pass-through as an axis (section 43). Quarterly regressions cannot pin it down: aluminium {n(f'{reg}.aluminum.price_x_volume.slope')} ({n(f'{reg}.aluminum.price_x_volume.lo')} to {n(f'{reg}.aluminum.price_x_volume.hi')}), phosphate {n(f'{reg}.dap.price_x_volume.slope')} ({n(f'{reg}.dap.price_x_volume.lo')} to {n(f'{reg}.dap.price_x_volume.hi')}), gold {n(f'{reg}.gold.price_x_volume.slope')} ({n(f'{reg}.gold.price_x_volume.lo')} to {n(f'{reg}.gold.price_x_volume.hi')}). Results are shown at 0.5, 0.75 and 1.0, with 1.0 the fixed-cost stress. The FY25 sensitivity note (Note 46.1.3) gives a filing-calibrated case, reported beside the axis (audit F1).
- Floating share from the interest rate risk note (section 53). {n('metrics.floating_share', 'pct1')} of principal reprices; the sukuk and SIDF loans are fixed and no swaps were held. Rates follow a SOFR-fitted Vasicek model; the riyal peg makes SOFR the common factor for SAIBOR (section 46).
- Common random numbers and antithetic pairs everywhere (sections 18, 23). Policy comparisons are differences on the same paths, which is what a lender acts on.

## Challenges

{REWRITE}

- Covenants, cost structure and a project capex schedule are not in the filings. Each became a stated assumption or an axis rather than a number.
- The FY25 debt note labels the USD sukuk "(SAR)"; the issuance note on the same page shows it is USD (section 45). The PDF text extraction also put note values on the wrong lines, so rows were mapped by order and checked against totals.
- The first headline, about 5% breach at zero capex, came from the fixed-cost assumption, not the balance sheet: with DAP volatility set to zero it falls to {n.cic(f'{vol}.dap_sigma_zero')}. That finding reshaped the project into the pass-through axis.
- At pass-through 0.5 the zero-capex breach is so rare that a pilot sees none, so the one-step cross-entropy shift failed: effective sample size {n('overnight["q4_importance__beta0.50"].rows_x3[0].is.effective_sample_size')}, mean weight {n('overnight["q4_importance__beta0.50"].rows_x3[0].is.mean_weight')}. The report relies on the crude estimate with the rule-of-three bound there (decision 68).
- Zero-hit estimates printed a [0, 0] interval, which claims certainty; they now carry the rule-of-three bound.
- The 2026 Hormuz closure happened after the FY25 base date; Ma'aden's Q2-26 DAP output fell 28% year on year (`inputs/disruption_events.csv`).

## What I learned

{REWRITE}

- One structural assumption can drive a headline more than every policy tested. The zero-capex breach moved from {n(f'{bb("1.00")}.zero_capex.high.p', 'pct')} to {n(f'{bb("0.50")}.zero_capex.high.p', 'pct')} with pass-through; the best collar moved it by {n(k.q7('1.00', 0.0) + '.diff', 'pts')}.
- Paired differences on common random numbers are far tighter than the levels they compare (CRN VRF {n(f'{vr_crn}.variance_reduction_factor')} on a 500m capex step).
- Variance reduction depends on the regime: antithetic pairs give VRF {n(f'{vr_ag}.variance_reduction_factor')} at guidance capex and {n(f'{vr_a0}.variance_reduction_factor')} in the zero-capex tail.
- Backtests are humbling: 12-month GBM bands covered realized prices less often than the 90% they claim.

## Next steps

1. Source the cost-of-sales split (sulphur, ammonia, alumina, power) and replace the pass-through axis with an estimate per segment.
2. Replace the Phosphate 3 ramp assumptions (capacity, ramp, margin at FY25 phosphate EBITDA per tonne) with a project schedule and offtake terms.
3. Obtain covenant terms; decide whether the audited FY25 or the interim H1-26 anchor is the base.
4. Replace the SOFR proxy with SAIBOR history; use implied volatility for the collar.
5. Price hedging costs under P so selection can rank hedge ratios on cost.

## How the software works

`inputs/assumptions.csv` holds every input with source, page and retrieval date; `src/inputs.py` reads it, and no financial literal lives in `src/`. `src/credit.py` is the deterministic waterfall, metrics, breakevens and funding gap. `src/credit_mc.py` draws correlated antithetic normals once (seed {n('stochastic.seed', 'raw')}) and maps them to prices and segment EBITDA at a chosen pass-through. `src/credit_passthrough.py` runs the Tier 2 grid at every pass-through on the same draws. The overnight items Q2-Q13 (`scripts/run_overnight.py`, modules in `src/`) cover tails, OU, backtests, collars, deferral, outages, rates, selection and variance reduction; each is cached in `results/overnight/` and merged into `results/credit.json` by `scripts/run_credit.py`. `src/credit_xlsx.py` writes a formula-live Excel model of the deterministic core plus value sheets for the simulations. Documents, README and slides are generated from the JSON by `scripts/build_*.py`, and tests check that every cited key resolves.

## Alternative approaches and trade-offs

| Choice | Alternative | Why this one |
|---|---|---|
| GBM, zero drift | OU on real prices (Q5) | Unit-root tests do not reject GBM; OU is run as model risk. They disagree in both directions (table below) |
| Annual steps | Monthly with quarterly LTM test (v0.1) | The leverage target is annual; monthly paths add noise, not decisions |
| Pass-through axis | One estimated value | Six quarters cannot estimate it; an axis shows how much the answer depends on it |
| One pass-through for all segments | Per segment | Keeps the grid one-dimensional; gold at 1.0 is run as a sensitivity |
| SOFR Vasicek | SAIBOR series | No SAIBOR history in the repo; the peg ties the two |
| UCB frontier | Point-estimate frontier | A lender wants confidence the limit holds; the Tier 2 grid also reports the LCB-based value |
| KN plus subset selection | Pick the best point estimate | Controls the chance of picking a worse policy at a 1-point indifference zone |
| Cross-entropy IS | Crude MC | Needed only in the rare-event corner (pass-through 0.5, zero capex) |

## Experiment results

All Tier 2 numbers use {n('passthrough.n_paths')} antithetic paths on the same draws; Q12 uses {n(f'{o}.q12_optimize.n_paths')}.

{t1}

{t2}

## Dec 1 additions (sensitivities beside the base)

Each row below is run on the same pre-drawn shocks as the base, so the differences are paired. None changes the base case. Guidance = {n('base.capex_guidance_2026', 'bn')}.

{dec1_tables(k)}

Figures: `results/figures/credit_passthrough.png` (breach vs capex by pass-through), `credit_frontier_by_passthrough.png`, `credit_passthrough_regression.png`, `q12_frontier.png`, `q7_collar.png`, `q9_deferral.png`, `q10_disruption.png`, `q11_rates.png`, `q5_ou_vs_gbm.png`, `q6_coverage.png`, `q13_variance_reduction.png`; pass-through 0.50 and 0.75 versions are in `results/figures/beta_0.50/` and `beta_0.75/`.

## Note 46.1.3 commodity sensitivity (finding)

FS Note 46.1.3 gives the effect of a 10% price move on profit before zakat, tax and severance, other variables constant. Dividing by 10% of FY25 segment revenue gives an implied pass-through; dividing by the model's own price slope (FY25 production x realized basis x FX x 10% of the FY25 Pink Sheet price) is a cross-check.

| Segment | Note 46.1.3, SAR m | Implied, segment revenue | Implied, model price slope |
|---|---|---|---|
{filing_rows(n)}

Aluminium and gold sit near 1.0, which is what the model assumes at pass-through 1.0. Phosphate is far lower, outside the 0.5-1.0 axis. The phosphate figure equals about 17% of FY25 phosphate segment revenue and matches no disclosed line; the likeliest reading is that it covers provisionally priced sales only (decision 58, `docs/input_verification.md`). So the phosphate ratio is a coverage share, not a pass-through, and this case is a lower bound on phosphate exposure, reported as a labelled case, not the base. With aluminium, gold and phosphate at the revenue-based values, zero-capex breach is {n.cic('passthrough.sensitivity.filing_note_46_1_3.block.zero_capex.high')}, breach at guidance capex {n.cic('passthrough.sensitivity.filing_note_46_1_3.block.headline[2].any_year')}, and the frontier is {k.frontier_range_at('passthrough.sensitivity.filing_note_46_1_3.block', '0.05')} at 5% and {k.frontier_range_at('passthrough.sensitivity.filing_note_46_1_3.block', '0.1')} at 10% (Tier 2 grid). At 100,000 paths: {k.frontier_range_at('passthrough.sensitivity.filing_note_46_1_3.block_100k', '0.05')} at 5%. The Q12 policy frontier at this case is in "Dec 1 additions".

## Rate sensitivity against the filing

{rate_text(n)}

## Are the results physically reasonable?

- At pass-through 1.0, {n.cic(f'{bb("1.00")}.share_paths_ebitda_nonpositive')} of paths end 2030 with EBITDA at or below zero, and the 2030 EBITDA P5 is {n(f'{bb("1.00")}.ebitda_2030_p5_p50_p95[0]', 'sar')} against FY25 {n('base.ebitda', 'sar')}. A diversified miner earning nothing for a year is extreme, which is why 1.0 is labelled a stress. At 0.5 the P5 is {n(f'{bb("0.50")}.ebitda_2030_p5_p50_p95[0]', 'sar')} and no path goes below zero.
- The monotone ordering holds: breach rises with capex on every curve and with pass-through at low capex, tested on common draws.
- The curves cross at high capex: lower pass-through also damps the upside that rescues high-capex paths.
- Segment EBITDA is linear in price with no curtailment or cost floor, so at pass-through 1.0 phosphate EBITDA turns negative after a fall of about half in the DAP price. The "infeasible" 5% frontier at 1.0 partly reflects that (audit F10). {k.none_note()}
- Bands under-cover realized prices, so if anything the price model is too calm: the DAP band missed most of 2020-22.

## What running the experiments taught me

{REWRITE}

- The frontier is a better output than a breach probability: it answers the lender's question in riyals, and its CI comes from the UCB rule.
- Model risk is the size of policy effects. OU minus GBM at guidance capex changes sign across pass-through values, from {n(k.q5('0.50', g) + '.diff_hat.diff', 'pts')} to {n(k.q5('1.00', g) + '.diff_hat.diff', 'pts')}.
- Long outages dominate short ones: a 12-month mean adds {n(k.q10('1.00') + '.diff', 'pts')} at 16bn and pass-through 1.0, against {n(k.q10('1.00', months=6.0) + '.diff', 'pts')} for 6 months.

## Fit to the class and to IEOR

| Model component | Lecture or source |
|---|---|
| Input modeling procedure: physics first, fit, tests and graphs, empirical fallback | L11 slide 17 |
| Dependence as an input; monthly versus annual correlation | L12 slide 21 |
| Sample size and accuracy statements | L10 slide 22; L11 slide 6 |
| Sensitivity and model risk | L12 slide 25; L13 slide 20 |
| CI for the difference, not overlapping CIs; joint confidence | L13 slide 28; L14 slide 10 |
| Many systems; subset selection | L13 slide 29; L14 slide 14 |
| Statistical vs practical significance (1-point indifference zone) | L14; L15 slide 2 |
| Ranking and selection (KN, indifference zone) | L15 slides 10, 13 |
| Sample average approximation and its validation | L16 slide 22; L17 slides 16-18 |
| Antithetic variates, control variates, importance sampling | IEOR 221 Module 10, pp. 9-11 |

For IEOR more broadly, the project is a decision under uncertainty with a stochastic constraint: choose the largest capex such that P(breach) <= 5% with confidence, then compare policies that relax the constraint.

## Proposal promises

`docs/proposal.md` is empty in the repo; promises are taken from the build plan.

{promises(c, k)}

## Limitations

- Pass-through is not estimated; results span 0.5 to 1.0.
- New-capacity EBITDA is off in the base; capex adds debt but earns nothing inside the horizon. The switchable Phosphate 3 ramp (decision 59) uses an ASSUMPTION capacity and ramp profile.
- FY25 base, before the 2026 Hormuz closure; Q1-Q2 2026 actuals already contain its effect.
- Refinancing assumed at the current blended rate plus the simulated rate move; refinancing risk is shown beside the model.
- Sigma from monthly returns x sqrt(12) is below the 12-month overlapping estimate (section 25).
- Inputs from secondary sources: ratings ({src('moodys_issuer_rating', '06-Feb-2025')}, standalone {src('moodys_standalone', '06-Feb-2025')}) are from a news report, not the Moody's report. The 2026 Hormuz row cites Wikipedia.
- Group EBITDA Q2-26 is a rounded headline (3,900) used in v0.1 and the Q3 corporate resampling.
- From the independent audit (`docs/AUDIT.md`, auditor's wording in quotes):
  - F2: "Stale anchor; the H1-26 interim is in `source/` but unused." H1-26 net debt 22,620.5 over LTM EBITDA 16,420.6 is 1.38x, not 1.34x; starting from 2026 prices instead of FY25 averages cuts zero-capex breach at 1.0 to {n(f'passthrough.sensitivity.start_prices_2026.by_beta["1.00"].zero_capex.high.p', 'pct')}.
  - F3: "The capex assumption, not price risk, drives the headline." Deterministic 2030 leverage at guidance capex is {n('waterfall_at_guidance[4].leverage', 'x')}; Phosphate 3 Phase 1 is due online by end-2026 and earns nothing in the model.
  - F4: "The funding stock assumes the RCF lives to 2030." The SAR 11.25bn RCF matures in December 2027 ({src('rcf_maturity', '31-Dec-25')}); the funding-gap cap assumes renewal.
  - F5: "The outage module is mis-costed and contradicted by 2026." Lost volume is costed at full revenue, and the Red Sea row measures rerouting, not lost volume.
  - F7 and F8 are closed (decision 61): Q2 quantile CIs use a pair bootstrap, the Q13 collar row uses independent iid streams, and every point estimate carries an interval.
  - F11: the model's +100bp cost, {n('metrics.rate_shock_cost', 'sar')}, is below the company's {src('rate_sens_100bp_filing', '31-Dec-25', 'sar')} (Note 46.1.2); see "Rate sensitivity against the filing" above.
  - F12-F13: tau_eff includes a prior-year zakat credit; annual GBM points used as annual averages raise year-1 variance while monthly sigma x sqrt(12) lowers it; the net is not quantified.
  - F14: `credit.json` records the git hash of the parent commit with no dirty flag; capex guidance 15,500 vs "approximately $4.2 billion" (15,750) in the Q1-26 release.

## How to run

```
git clone <repo> && cd <repo>
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # Python 3.11+
.venv/Scripts/python -m pytest
.venv/Scripts/python scripts/run_all.py          # results/*.json, tables, figures, Excel; never fetches
.venv/Scripts/python scripts/run_all.py --full   # also recomputes overnight items Q2-Q13 at three pass-through values
.venv/Scripts/python scripts/build_readme.py
.venv/Scripts/python scripts/build_draft_report.py
.venv/Scripts/python scripts/build_final_docs.py
.venv/Scripts/python scripts/build_interview_qa.py
.venv/Scripts/python scripts/build_slides.py
```

`run_all.py --out-dir PATH` writes everything under PATH instead of `results/`.
"""


def credit_memo(c):
    k = dr.Keys(c)
    k.checks()
    r, g = Notes(c), k.g
    src = Src()
    seg = {s: src.v(f"{s}_ebitda", "FY25") for s in ("al", "phosphate", "bmnm")}
    tot = sum(seg.values())
    be = k.n.find("breakeven", scenario="flat", threshold=3.0)
    be20 = k.n.find("breakeven", scenario="minus20", threshold=3.0)
    f = lambda b, lim="0.05", **kw: r(k.q12(b, **kw) + f'["gbm_{lim}"]', "bn")
    for b in BETAS:  # "deferral is the only mitigant tested that moves breach by more than a point"
        dr.claim(abs(k.n.v(k.q7(b, g) + ".diff")) < 0.01 and abs(k.n.v(k.q11(b, 0.5) + ".vs_unswapped.diff")) < 0.01
                 and k.n.v(k.q9(b) + ".diff") < -0.01, f"only deferral moves breach by more than a point at {b}")
    text = f"""# Credit memo: Ma'aden capex financing (DRAFT)

DRAFT. Generated by `scripts/build_final_docs.py`. Numbers come from `results/credit.json` (footnoted key paths) and `inputs/assumptions.csv`. Model output, not a forecast.

**Recommendation.** Do not size facilities to 2026 guidance capex held constant. Size to the capex frontier for the pass-through the bank accepts, and make the cost-of-sales split a condition before final sizing.

**Borrower.** Saudi Arabian Mining Company (Ma'aden). PIF owns {src('pif_stake', '31-Dec-25', 'pct1')}. Moody's {src('moodys_issuer_rating', '06-Feb-2025')} issuer rating, standalone {src('moodys_standalone', '06-Feb-2025')} (secondary report). FY25 segment EBITDA: phosphate {seg['phosphate'] / tot:.0%}, aluminium {seg['al'] / tot:.0%}, base metals and new minerals (gold) {seg['bmnm'] / tot:.0%} of the segment total [`assumptions.csv: phosphate_ebitda, al_ebitda, bmnm_ebitda (FY25)`]. Leverage {r('metrics.leverage', 'x')} at 31-Dec-25 against a 2-3x target; liquidity {r('metrics.liquidity', 'sar')}, which assumes the SAR 11.25bn revolving facility maturing December 2027 (Note 35.9) is renewed. {r('metrics.floating_share', 'pct1')} of principal is floating; no swaps held. A 100bp rise costs {r('rate_sensitivity_vs_filing["31-Dec-25"].model_variable_year_end', 'sar')} a year in the model against the company's {r('rate_sensitivity_vs_filing["31-Dec-25"].filing', 'sar')} (Note 46.1.2, basis not stated). Covenant levels are not disclosed; 3.0x is used as the ceiling.

**Base case.** FY25 EBITDA {r('base.ebitda', 'sar')} held flat carries {r(f'{be}.breakeven_capex', 'bn')} a year of capex before 2030 leverage reaches 3.0x; at EBITDA 20% lower, {r(f'{be20}.breakeven_capex', 'bn')}. Guidance is {r('base.capex_guidance_2026', 'bn')}; held constant to 2030 with no EBITDA from new capacity it takes leverage to {r('waterfall_at_guidance[4].leverage', 'x')} in 2030. FY25 actual capex was {src('capex_total_fy25', 'FY25', 'bn')}.

**Downside.** Correlated price paths, {r('passthrough.n_paths')} antithetic paths, results at three pass-through values (share of a revenue change reaching EBITDA; 1.0 = costs fixed):

| | 0.50 | 0.75 | 1.00 |
|---|---|---|---|
| P(max L > 3.0x), zero capex | {' | '.join(r.ci(f'{bb(b)}.zero_capex.high') for b in BETAS)} |
| P(max L > 3.0x), {g / 1e3:.1f}bn a year | {' | '.join(r.ci(k.hl(b)) for b in BETAS)} |
| Capex frontier, 5% limit | {' | '.join(f(b) for b in BETAS)} |
| Capex frontier, 10% limit | {' | '.join(f(b, '0.1') for b in BETAS)} |

Frontier = largest constant capex whose 95% upper bound on breach probability is at or below the limit. {k.none_note(False)} Filing-calibrated case (FS Note 46.1.3 sensitivities over 10% of FY25 segment revenue imply pass-through {r('passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.dap')} for phosphate, {r('passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.aluminum')} for aluminium, {r('passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.gold')} for gold; the phosphate figure covers only part of segment revenue, decision 58): frontier {r('passthrough.sensitivity.filing_note_46_1_3.block.frontier.high["0.05"].s_star_ucb', 'bn')} at 5%, {r('passthrough.sensitivity.filing_note_46_1_3.block.frontier.high["0.1"].s_star_ucb', 'bn')} at 10% (Tier 2 grid).

**Mitigants compared** (change in breach probability, percentage points, paired; pass-through 0.50 / 0.75 / 1.00):

| Mitigant | Effect | Cost |
|---|---|---|
| 75% aluminium zero-cost collar, {g / 1e3:.1f}bn | {' / '.join(r(k.q7(b, g) + '.diff', 'pts') for b in BETAS)} | Zero premium; upside above the call strike given up |
| Collar effect on the 5% frontier | {' / '.join(f(b, hedge=0.75) for b in BETAS)} vs no policy above | as above |
| Defer 50% of capex when leverage > 2.0x, 16bn | {' / '.join(r(k.q9(b) + '.diff', 'pts') for b in BETAS)} | {r(k.q9('1.00') + '.ebitda_forgone_per_year.mean', 'sar')} EBITDA a year forgone; backlog {r(k.q9('1.00') + '.mean_backlog_2030', 'sar')} at 2030 (at 1.00) |
| 50% pay-fixed swap, 16bn | {' / '.join(r(k.q11(b, 0.5) + '.vs_unswapped.diff', 'pts') for b in BETAS)} | 5-year swap rate {r('overnight.q11_rates.swap_rate_5y', 'pct')} |
| Tenor | not modeled; maturities refinanced | |

**Recommended structure.** Capex-linked facility with availability stepping down if net debt / EBITDA passes 2.0x, which is the deferral trigger above; deferral is the only mitigant tested that moves breach by more than a point. A collar alone does not change the decision. Rate hedging is second order.

**Key risks and what would change the view.**
- Cost pass-through: evidence of input costs moving with product prices (pass-through near 0.5) moves the 5% frontier to {f('0.50')}; fixed costs remove it.
- Export outages: at the history rate (3 events in 45 years) a year-long outage with a 50% haircut adds {' / '.join(r(k.q10h(b) + '.diff', 'pts') for b in BETAS)} at 16bn; the stress case at 0.5 a year adds {' / '.join(r(k.q10(b) + '.diff', 'pts') for b in BETAS)}. In Q2-26, during the Hormuz closure, DAP output fell 28% (the release cites sulfur supply and logistics) while group EBITDA rose 3% on higher DAP prices.
- Price model: OU instead of GBM changes zero-capex breach at 1.00 from {r(k.q5('1.00', 0.0) + '.p_gbm.p', 'pct')} to {r(k.q5('1.00', 0.0) + '.p_ou_c.p', 'pct')} (Kendall-corrected fit; {r(k.q5('1.00', 0.0) + '.p_ou_hat.p', 'pct')} with the raw fit); backtest bands under-cover.
- Not modeled: new-capacity EBITDA (Phosphate 3 Phase 1 due online by end-2026), the H1-26 balance sheet (about 1.38x), covenant terms, sovereign support (the rating uplift from baa3 to Baa1).

{r.block()}
"""
    return text


def speak_pct(v):
    if v == 0:
        return "zero"
    return f"{100 * v:.1f} percent" if v >= 0.001 else "under a tenth of a percent"


def speak_bn(v):
    return "no capex level at all" if v is None else f"{v / 1e3:.1f} billion riyals"


def speak_pts(v):
    return f"{abs(100 * v):.0f} points"


SECTIONS = [("Hook", 40), ("The question", 55), ("The model", 80), ("Costs decide the answer", 70), ("What the data says about costs", 60),
            ("Policies", 85), ("Outages", 55), ("Model risk", 80), ("What a lender should do", 75)]


def video_script(c):
    k = dr.Keys(c)
    k.checks()
    n, g = k.n, k.g
    v = n.v
    used = []

    def val(path):
        used.append(path)
        return v(path)

    be = n.find("breakeven", scenario="flat", threshold=3.0)
    z = {b: val(f"{bb(b)}.zero_capex.high.p") for b in BETAS}
    fr5 = {b: val(k.q12(b) + '["gbm_0.05"]') for b in BETAS}
    fr10 = {b: val(k.q12(b) + '["gbm_0.1"]') for b in BETAS}
    hl = {b: val(k.hl(b) + ".p") for b in BETAS}
    q9 = {b: val(k.q9(b) + ".diff") for b in BETAS}
    q10 = {b: val(k.q10(b) + ".diff") for b in BETAS}
    q10h = {b: val(k.q10h(b) + ".diff") for b in BETAS}
    fr5a = {b: val(k.q12a(b) + '["gbm_0.05"]') for b in BETAS}
    z_se = val(f"{bb('1.00')}.zero_capex.high.se")
    spot = val('passthrough.sensitivity.start_prices_2026.named_capex["0.75"].guidance.any_year_high.p')
    selg = dr.ov("q12_optimize", "0.75") + ".selection_guidance"
    sel_best = val(selg + ".kn_best_config")
    sel_cap = val(selg + ".delta_justification.delta_in_capex_sar_m")
    dr.claim(all(fr5a[b] is None or (fr5[b] is not None and fr5a[b] < fr5[b]) for b in BETAS), "annual-scale frontier below monthly")
    dr.claim(spot < hl["0.75"], "spot start lowers guidance breach")
    col = {b: val(k.q12(b, hedge=0.75) + '["gbm_0.05"]') for b in BETAS}
    lev = val("metrics.leverage")
    bkv = val(f"{be}.breakeven_capex")
    gl = val(f"{bb('1.00')}.share_paths_ebitda_nonpositive.p")
    ou = val(k.q5("1.00", 0.0) + ".p_ou_c.p")
    pool1m = val(k.POOL + ".p")
    floor5 = val(k.FLOOR + ".s_star_ucb")
    sel_sub = val(selg + ".subset_survivors")
    sel_rows = val(selg + ".rows")
    sel_cfg = {sel_rows[i]["config"] for i in sel_sub}
    dr.claim(sel_cfg == {"hedge 75%, defer 50% above 2x, swap 0%", "hedge 75%, defer 50% above 2x, swap 50%"}, "subset keeps the collar-plus-deferral pair")
    p0, p0f = (val(f"passthrough.sensitivity.start_prices_2026.{x}") for x in ("p0", "p0_fy25"))
    dr.claim(all(p0[m] > p0f[m] for m in p0f), "2026 start prices above FY25 averages for all three")
    dapcov = val("overnight.q6_backtest.rolling.dap.full.gbm.coverage")
    al = val("passthrough_regression.segments.aluminum.price_x_volume.slope")
    fil_b = val("passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.dap")
    fil_f = val('overnight.q12_optimize__filing.frontier[0]["gbm_0.05"]')
    a = Assumptions()
    seg = {s: a.num(f"{s}_ebitda", "FY25") for s in ("al", "phosphate", "bmnm")}
    phos_share = seg["phosphate"] / sum(seg.values())
    dr.claim(abs(val("passthrough_regression.segments.gold.price_x_volume.slope") - 1) < abs(al - 1), "gold estimate closer to one than aluminium")
    lines = {
        "Hook": [
f"Ma'aden guides about {g / 1e3:.1f} billion riyals of capital spending for 2026. In 2025 it earned about {val('base.ebitda') / 1e3:.1f} billion before interest, tax and depreciation.",
            "So a lender has to ask how much of that spending the balance sheet can carry if commodity prices turn against it.",
            "My answer is that it depends on one number the company does not publish. And that number matters more than any hedge.",
            "In the next ten minutes I will show how I got there, what the simulation says, and what I would ask Ma'aden for if I were the lender.",
        ],
        "The question": [
f"At the end of 2025 Ma'aden's net debt was {lev:.2f} times those earnings.",
            "Management targets two to three times. I treat three times as the ceiling, because the loan covenants are not disclosed.",
            f"If earnings stayed flat at the 2025 level, Ma'aden could spend about {bkv / 1e3:.1f} billion riyals a year and reach three times only in 2030.",
            "But earnings do not stay flat. They follow aluminium, phosphate fertilizer and gold prices.",
            "Phosphate is more than half of segment earnings, and fertilizer prices have swung hard in the last five years." if phos_share > 0.5 else "Phosphate is the largest segment, and fertilizer prices have swung hard in the last five years.",
            "So the real question is about risk. How much capex can Ma'aden carry and still keep the chance of passing three times small?",
        ],
        "The model": [
            "So I simulate ten thousand price paths for the three commodities, and a hundred thousand when I search for the frontier. They are correlated the way their monthly World Bank prices have been.",
            "Each path runs through a debt waterfall. Interest, tax, capex and dividends come out, and debt rolls forward to 2030.",
            "I count how often leverage passes three times. The same random draws are reused for every capex level and every policy, so the comparisons are fair.",
            "Every input comes from Ma'aden's 2025 annual report, its quarterly results, or World Bank price data, and each one is logged with its page.",
            "The prices follow geometric Brownian motion with no drift, so I am not betting on prices going up or down.",
            "To make the estimates tighter I use antithetic pairs. For every path I also run its mirror image. That cuts the noise a lot at guidance capex, but hardly at all in the far tail.",
            "Then I ask for the largest capex where I am 95 percent confident the breach chance is at most 5 percent. I call that the capex frontier.",
            "That is the number a lender actually needs. It is in riyals, and it comes with its own confidence built in.",
        ],
        "Costs decide the answer": [
            "The first result surprised me. Even with zero capex the breach chance was about 5 percent.",
            "That came from one assumption. I had held costs fixed, so every drop in fertilizer prices hit earnings in full.",
            "So I made it an axis. Pass-through is the share of a revenue change that reaches earnings. One means costs are fixed.",
            f"At pass-through one, zero capex breaches {speak_pct(z['1.00'])} of the time, plus or minus {1.96 * 100 * z_se:.1f} points with 95 percent confidence. At 0.75 it is {speak_pct(z['0.75'])}. At 0.5 not one of ten thousand paths breaches." if z['0.50'] == 0 else f"At pass-through one, zero capex breaches {speak_pct(z['1.00'])} of the time. At 0.75 it is {speak_pct(z['0.75'])}. At 0.5 it is {speak_pct(z['0.50'])}.",
            f"And the frontier at a 5 percent limit goes from {speak_bn(fr5['1.00'])} to {speak_bn(fr5['0.75'])} to {speak_bn(fr5['0.50'])}.",
            f"At pass-through one that is a knife edge. Two million paths put zero-capex breach at {100 * pool1m:.2f} percent, just over the limit. And if a segment stopped losing money once its earnings hit zero, the frontier would be about {speak_bn(floor5)}.",
            "Because every pass-through value uses the same random draws, those differences are measured on matched paths. They are not noise.",
        ],
        "What the data says about costs": [
            "So which pass-through is right? I tried to estimate it from six quarters of segment results.",
            f"For aluminium the estimate is about {al:.2f}, but the range runs from below zero to well above one.",
            "Phosphate is worse, because the Hormuz closure cut volumes while prices rose. The data cannot tell the cases apart.",
            "Gold looks closer to one, which makes sense. Mining costs do not rise because the gold price does.",
            f"The annual report has one more clue. Its price sensitivity table puts aluminium and gold close to one, but for phosphate it covers only about {fil_b:.2f} of segment revenue, which looks like provisionally priced sales only. So I show it as a separate case, and read it as a floor on phosphate risk. In that case the frontier at 5 percent is about {fil_f / 1e3:.1f} billion riyals, close to my low end.",
            "That is a finding, not a failure. It tells a lender exactly what to ask the company for. The split of cost of sales into sulphur, ammonia, alumina and power, and the basis of that sensitivity table.",
        ],
        "Policies": [
            "Next I tested what Ma'aden could do about it.",
            f"A zero-cost collar on 75 percent of aluminium moves the frontier only a little, to {speak_bn(col['0.75'])} at pass-through 0.75.",
            f"Deferring half of capex when leverage passes two times works much better at high capex. At 16 billion it cuts the breach chance by {speak_pts(q9['1.00'])} with costs fixed and {speak_pts(q9['0.50'])} at pass-through 0.5.",
            "But deferral costs earnings and pushes spending past 2030.",
            f"With costs fixed it gives up about {val(k.q9('1.00') + '.ebitda_forgone_per_year.mean'):.0f} million riyals of earnings a year and leaves about {val(k.q9('1.00') + '.mean_backlog_2030') / 1e3:.1f} billion of projects unfinished in 2030.",
            f"Fixing the interest rate on half the floating debt barely moves anything. Ma'aden held no swaps at the end of 2025, and about {100 * val('metrics.floating_share'):.0f} percent of its debt floats, but rate moves are small next to commodity moves.",
            f"To rank the policies I ran a sequential selection procedure at guidance capex, where they really differ. Its indifference zone is one point of breach chance, worth about {sel_cap / 1e3:.1f} billion riyals of capex a year. The winner is the 75 percent collar plus deferring half of capex above two times. Adding the swap makes no practical difference.",
        ],
        "Outages": [
            "In 2026 the Strait of Hormuz closed, and Ma'aden's fertilizer output fell by 28 percent.",
            "The tanker war, the Red Sea attacks and Hormuz make three long shipping disruptions in 45 years. That is about one every fifteen years.",
            f"At that rate, a year-long outage that halves exports adds {100 * min(q10h.values()):.0f} to {100 * max(q10h.values()):.0f} points to the breach chance at 16 billion.",
            f"If outages instead came once every two years, it would add {100 * q10['1.00']:.0f} to {100 * q10['0.50']:.0f} points. That is a stress scenario, not something history supports.",
            "And in the real 2026 episode group earnings still rose, because fertilizer prices went up while volumes fell.",
        ],
        "Model risk": [
            f"The price model matters too. With mean reversion instead of a random walk, zero-capex breach falls to {speak_pct(ou)} with costs fixed, once the fit is corrected for small-sample bias.",
            "Mean reversion pulls prices back toward their long-run level. That removes the deep tail when capex is low, but it also removes the upside that helps when capex is high.",
            f"And the backtest is humbling. The simulated price bands caught fertilizer prices only {100 * dapcov:.0f} percent of the time against a 90 percent target.",
            f"Part of the reason is the calibration. I estimated volatility and correlation from monthly moves. Over a whole year aluminium and fertilizer move together much more. With yearly estimates the frontier at 0.75 falls from {speak_bn(fr5['0.75'])} to {speak_bn(fr5a['0.75'])}.",
            "So my base understates joint downside risk, and I report the frontier as a range between the two.",
            f"One check cuts the other way. If I start from 2026 prices instead of 2025 averages, the breach chance at guidance falls from {speak_pct(hl['0.75'])} to {speak_pct(spot)} at 0.75, because all three prices start above their 2025 averages.",
        ],
        "What a lender should do": [
            f"At every pass-through and calibration I tested, guidance capex is above the frontier even at a 10 percent limit. At most it is {speak_bn(fr10['0.50'])}.",
            f"With guidance capex the breach chance is between {100 * hl['0.50']:.0f} and {100 * hl['1.00']:.0f} percent.",
            f"Costs fixed is a stress. In that case {100 * gl:.1f} percent of paths end with no earnings at all.",
            "So the question for the lender is not which hedge to buy. It is how Ma'aden's costs move when its prices move.",
            f"Guidance is also more than twice what Ma'aden actually spent in 2025, which was about {val('passthrough.named_capex.by_beta[\"1.00\"].ramp_off.fy25_actual.capex') / 1e3:.1f} billion. At that level the breach chance runs from {speak_pct(val('passthrough.named_capex.by_beta[\"0.50\"].ramp_off.fy25_actual.any_year_high.p'))} to {speak_pct(val('passthrough.named_capex.by_beta[\"1.00\"].ramp_off.fy25_actual.any_year_high.p'))}.",
            f"New projects also earn money. If every riyal of capex earns 10 percent from two years after it is spent, the breach chance at guidance falls from {speak_pct(hl['0.75'])} to {speak_pct(val('passthrough.sensitivity.capex_return.named_capex[\"0.75\"].guidance.any_year_high.p'))} at 0.75. Guidance is still above the frontier.",
            "There are things I did not model. I do not know the covenant terms. And I gave no credit for support from the government or the sovereign fund.",
            "Get the cost answer, and the frontier follows. Thank you.",
        ],
    }
    out = ["# Video script (DRAFT)", "",
           "DRAFT. Ten minutes, spoken register. Generated by `scripts/build_final_docs.py`; numbers are rounded for speech and their keys are listed after the script. Headings carry timings; spoken lines are plain paragraphs.", ""]
    t = 0
    for name, secs in SECTIONS:
        out += [f"## {name} ({t // 60}:{t % 60:02d} to {(t + secs) // 60}:{(t + secs) % 60:02d})", ""]
        out += [line for s in lines[name] for line in (s, "")]
        t += secs
    out += [f"Total {t // 60}:{t % 60:02d}.", "", "## Numbers used", "", "| Key | Value |", "|---|---|"]
    show = lambda x: x if not isinstance(x, float) else (f"{x:,.0f}" if abs(x) >= 100 else f"{x:.4g}")
    out += [f"| `{p}` | {show(v(p))} |" for p in dict.fromkeys(used)]
    return "\n".join(out) + "\n", t


def spoken_lines(text):
    """Lines read aloud: everything before 'Numbers used' that is not a heading, the DRAFT note or the total."""
    body = text.split("## Numbers used")[0]
    return [ln for ln in body.splitlines() if ln and not ln.startswith(("#", "DRAFT", "Total "))]


def main():
    c = json.loads((ROOT / "results" / "credit.json").read_text())
    (ROOT / "docs" / "final_report_generated.md").write_text(final_report(c), encoding="utf-8", newline="\n")
    (ROOT / "docs" / "credit_memo.md").write_text(credit_memo(c), encoding="utf-8", newline="\n")
    script, _ = video_script(c)
    (ROOT / "docs" / "video_script.md").write_text(script, encoding="utf-8", newline="\n")
    print("wrote docs/final_report_generated.md, docs/credit_memo.md, docs/video_script.md")


if __name__ == "__main__":
    main()
