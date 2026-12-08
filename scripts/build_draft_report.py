"""Generate docs/draft_report.md and docs/slides_outline.md from results/credit.json. Numbers are read, never typed:
each one is printed with the credit.json key path it came from. Results are shown at three pass-through values side by
side (decisions.md section 43). Qualitative claims are checked against the numbers with claim(); a failed check stops
the build instead of printing a sentence the results no longer support."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKEN = re.compile(r'\.?([A-Za-z_]\w*)|\[(\d+)\]|\["([^"]+)"\]')
BETAS = ("0.50", "0.75", "1.00")
LEGACY = "1.00"


def resolve(c, path):
    v = c
    for name, idx, key in TOKEN.findall(path):
        v = v[int(idx)] if idx else v[name or key]
    return v


def hormuz_ebitda():
    """Q2-26 vs Q2-25 group EBITDA change from assumptions.csv, cited."""
    sys.path.insert(0, str(ROOT))
    from src.inputs import Assumptions
    a = Assumptions()
    v = a.num("group_ebitda", "Q2-26") / a.num("group_ebitda", "Q2-25") - 1
    return f"{v:+.0%} [`assumptions.csv: group_ebitda (Q2-26), group_ebitda (Q2-25)`]"


def claim(cond, what):
    if not cond:
        raise AssertionError(f"claim no longer supported by results: {what}")


def ov(name, b):
    """Key path of an overnight item at pass-through b (beta 1.0 keeps the legacy key)."""
    return f"overnight.{name}" if b == LEGACY else f'overnight["{name}__beta{b}"]'


def bb(b):
    return f'passthrough.by_beta["{b}"]'


def fmt(v, kind):
    if v is None:
        return "infeasible"
    if kind == "sar":
        return f"SAR {v:,.0f}m"
    if kind == "bn":
        return f"{v / 1e3:,.1f}bn"
    if kind == "pct":
        return f"{100 * v:.2g}%" if 0 < abs(v) < 1e-4 else f"{100 * v:.2f}%"
    if kind == "pct1":
        return f"{100 * v:.1f}%"
    if kind == "pts":
        return f"{100 * v:+.2f} pts"
    if kind == "x":
        return f"{v:.2f}x"
    if kind == "raw":
        return str(v)
    return f"{v:,.3g}" if abs(v) < 100 else f"{v:,.0f}"


class Cite:
    """cite(path, kind) formats the value at path and appends the path. kind: see fmt()."""

    def __init__(self, c):
        self.c = c

    def v(self, path):
        return resolve(self.c, path)

    def find(self, path, **match):
        rows = resolve(self.c, path)
        hits = [i for i, r in enumerate(rows) if all(r.get(k) == v for k, v in match.items())]
        if len(hits) != 1:
            raise KeyError(f"{path} {match}: {len(hits)} matches")
        return f"{path}[{hits[0]}]"

    def __call__(self, path, kind="num"):
        return f"{fmt(resolve(self.c, path), kind)} [`{path}`]"

    def ci(self, path, kind="pct", mean="p"):
        """Point with its CI: path is a dict holding mean, lo and hi."""
        return f"{self(f'{path}.{mean}', kind)}, 95% CI {self(f'{path}.lo', kind)} to {self(f'{path}.hi', kind)}"

    def cic(self, path, kind="pct", mean="p"):
        """Compact: point (lo to hi) with one citation of the CI object."""
        d = resolve(self.c, path)
        return f"{fmt(d[mean], kind)} ({fmt(d['lo'], kind)} to {fmt(d['hi'], kind)}) [`{path}`]"

    def diff(self, path, kind="pts"):
        return self.ci(path, kind, "diff")


def btable(rows, first="Result"):
    out = [f"| {first} | " + " | ".join(f"pass-through {float(b):.2f}" for b in BETAS) + " |", "|---|---|---|---|"]
    out += [f"| {label} | " + " | ".join(f(b) for b in BETAS) + " |" for label, f in rows]
    return "\n".join(out)


class Keys:
    """Row lookups shared by every generated document."""

    def __init__(self, c):
        self.c, self.n = c, Cite(c)
        self.g = c["base"]["capex_guidance_2026"]

    def hl(self, b, x=3.0):
        return self.n.find(f"{bb(b)}.headline", threshold=x, capex=self.g) + ".any_year"

    def tier2_frontier(self, b, lim="0.05"):
        return f'{bb(b)}.frontier.high["{lim}"]'

    def q12(self, b, hedge=0.0, trigger=None, defer=0.0, swap=0.0):
        return self.n.find(f"{ov('q12_optimize', b)}.frontier", hedge=hedge, trigger=trigger, defer=defer, swap=swap)

    def q12a(self, b, hedge=0.0, trigger=None, defer=0.0, swap=0.0):
        """Q12 frontier row at the annual-scale price calibration (decisions 65)."""
        return self.n.find(f'overnight["q12_optimize__annual_beta{b}"].frontier', hedge=hedge, trigger=trigger, defer=defer, swap=swap)

    def q10h(self, b, capex=16000.0, months=12.0, haircut=0.5):
        """Q10 outage row at the rate the cited history supports (decisions 69)."""
        return self.n.find(f"{ov('q10_disruption', b)}.history_rows", capex=capex, mean_months=months, haircut=haircut)

    def q7(self, b, capex, ratio=0.75):
        return self.n.find(f"{ov('q7_collar', b)}.gbm.rows", capex=capex, ratio=ratio)

    def q9(self, b, capex=16000.0):
        return self.n.find(f"{ov('q9_deferral', b)}.rows", capex=capex, trigger=2.0, defer=0.5, roic=0.1)

    def q10(self, b, capex=16000.0, lam=0.5, months=12.0, haircut=0.5, law="exponential"):
        return self.n.find(f"{ov('q10_disruption', b)}.rows", capex=capex, mean_months=months, haircut=haircut, law=law,
                           **{"lambda": lam})

    def q11(self, b, swap=0.0, capex=16000.0):
        return self.n.find(f"{ov('q11_rates', b)}.rows", capex=capex, swap_share=swap)

    def q5(self, b, capex):
        return self.n.find(f"{ov('q5_ou', b)}.rows", capex=capex)

    def q3(self, b):
        return self.n.find(f"{ov('q3_corporate', b)}.rows", capex=self.g)

    def q4(self, b):
        return f"{ov('q4_importance', b)}.rows_x3[0]"

    def frontier_range(self, b, lim="0.05"):
        """Tier 2 grid frontier: UCB-based s* (conservative) to LCB-based s* (optimistic)."""
        return self.frontier_range_at(bb(b), lim)

    def frontier_range_at(self, blk, lim="0.05"):
        f = f'{blk}.frontier.high["{lim}"]'
        n = self.n
        if n.v(f"{f}.s_star_ucb") is None:
            return f"infeasible at the UCB [`{f}.s_star_ucb`]; LCB-based {n(f'{f}.s_star_lcb', 'bn')}"
        return f"{n(f'{f}.s_star_ucb', 'bn')} to {n(f'{f}.s_star_lcb', 'bn')}"

    POOL = "joint_confidence.zero_capex_beta_1_pooled_1m.constant_rate"
    FLOOR = 'passthrough.sensitivity.segment_ebitda_floor.by_beta["1.00"].frontier.high["0.05"]'

    def none_note(self, cited=True):
        """B14 qualifier for the pass-through 1.0 'infeasible' 5% frontier (decisions 70, 71)."""
        n = self.n
        pool, gap = n.v(self.POOL), n.v(self.POOL.replace("constant_rate", "constant_rate.gap_to_limit_pts"))
        fl = n.v(f"{self.FLOOR}.s_star_ucb")
        if cited:
            return (f"At pass-through 1.00 \"infeasible\" is a knife-edge, not a finding that zero capex is unsafe: zero-capex breach pooled over two "
                    f"1M-path runs is {n.cic(self.POOL)}, {gap:.2f} points above the 5% limit, and with segment EBITDA floored at zero "
                    f"the 5% grid frontier is {n(f'{self.FLOOR}.s_star_ucb', 'bn')}.")
        return (f"At 1.00, infeasible is a knife-edge: zero-capex breach is {fmt(pool['p'], 'pct')} ({fmt(pool['lo'], 'pct')} to "
                f"{fmt(pool['hi'], 'pct')}) on 2M paths, {gap:.2f} points over 5%; floored segment EBITDA gives {fmt(fl, 'bn')}.")

    def checks(self):
        """Qualitative claims made in the documents, checked here."""
        n, g = self.n, self.g
        pool = n.v(self.POOL)
        claim(pool["lo"] > 0.05 and pool["gap_to_limit_pts"] < 0.1, "pooled 1M zero-capex breach above 5% by under 0.1 point")
        claim(n.v(f"{self.FLOOR}.s_star_ucb") is not None, "floored EBITDA gives a feasible 5% frontier at 1.0")
        z = {b: n.v(f"{bb(b)}.zero_capex.high.p") for b in BETAS}
        claim(z["0.50"] <= z["0.75"] <= z["1.00"], "zero-capex breach rises with pass-through")
        claim(n.v(f"{bb('1.00')}.zero_capex.high.lo") > 0.05 * 0.9, "zero-capex breach near or above 5% at pass-through 1.0")
        claim(n.v(f"{bb('0.50')}.zero_capex.high.hi") < 0.01, "zero-capex breach below 1% at pass-through 0.5")
        for b in BETAS:
            f = n.v(f"{self.q12(b)}")
            claim(f["gbm_0.1"] is not None and f["gbm_0.1"] < g, f"guidance above the 10% frontier at {b}")
        claim(n.v(f"{self.q12('1.00')}")["gbm_0.05"] is None, "no-policy 5% frontier infeasible at pass-through 1.0")
        hi_grid = {b: n.v(f"{bb(b)}.capex_grid.high") for b in BETAS}
        top = {b: hi_grid[b][-1]["p"] for b in BETAS}
        claim(top["0.50"] > top["1.00"], "curves cross: at the top of the grid lower pass-through breaches more")
        q9 = {b: n.v(f"{self.q9(b)}.diff") for b in BETAS}
        claim(q9["0.50"] < q9["0.75"] < q9["1.00"] < 0, "deferral helps more at lower pass-through")
        q7 = {b: n.v(f"{self.q7(b, g)}.diff") for b in BETAS}
        claim(all(abs(v) < 0.05 for v in q7.values()), "75% collar moves guidance breach by under 5 pts")
        q10 = {b: n.v(f"{self.q10(b)}.diff") for b in BETAS}
        claim(all(v > 0.2 for v in q10.values()), "year-long outages add more than 20 pts at 16bn")
        for s in ("aluminum", "dap", "gold"):
            r = n.v(f"passthrough_regression.segments.{s}.price_x_volume")
            claim(r["lo"] < 0.5 and r["hi"] > 1.0, f"{s} price x volume interval contains 0.5 and 1.0")
        for b in BETAS:
            a, h = n.v(f"{self.q12(b)}")["gbm_0.05"], n.v(f"{self.q12(b, hedge=0.75)}")["gbm_0.05"]
            claim(h is not None and h - (a or 0.0) < 600, f"75% collar moves the 5% frontier by under 600m at {b}")
        return z


def text(c, r=None):
    k = Keys(c)
    n, g, o = k.n, k.g, "overnight"
    k.checks()
    be = n.find("breakeven", scenario="flat", threshold=3.0)
    be20 = n.find("breakeven", scenario="minus20", threshold=3.0)
    reg = "passthrough_regression.segments"
    q12 = f"{o}.q12_optimize"
    edge = f"{q12}.zero_capex_no_policy_large_sample"
    vol = f"{q12}.zero_capex_breach_by_volatility_source"
    q13 = f"{o}.q13_variance_reduction.rows"
    vr_a0 = n.find(q13, technique="antithetic", estimand="P(max L > 3x), capex 0")
    vr_ag = n.find(q13, technique="antithetic", estimand=f"P(max L > 3x), capex {g:.0f}")
    vr_cv = n.find(q13, technique="control variate", estimand="Asian put price, geometric control")
    vr_crn = n.find(q13, technique="CRN", estimand=f"P difference, capex {g + 500:.0f} vs {g:.0f}")
    q8 = n.find(f"{o}.q8_asian.rows", capex=16000.0, ratio=0.75)
    fit = f"{o}.q5_ou.fit.hat.params"
    bt = f"{o}.q6_backtest.rolling"
    sens = "passthrough.sensitivity"
    dc = "debt_currency"
    last = len(c["passthrough"]["by_beta"][LEGACY]["capex_grid"]["high"]) - 1
    hm = hormuz_ebitda()
    fil = f"{sens}.filing_note_46_1_3"

    headline = btable([
        ("P(max L > 3.0x), zero capex", lambda b: n.cic(f"{bb(b)}.zero_capex.high")),
        (f"P(max L > 3.0x), capex {g / 1e3:.1f}bn a year (marker)", lambda b: n.cic(k.hl(b))),
        ("Capex frontier at a 5% limit, Tier 2 grid (UCB to LCB)", lambda b: k.frontier_range(b, "0.05")),
        ("Capex frontier at a 10% limit, Tier 2 grid", lambda b: k.frontier_range(b, "0.1")),
        ("Q12 frontier at 5%, no policy", lambda b: n(f"{k.q12(b)}[\"gbm_0.05\"]", "bn")),
        ("Q12 frontier at 5%, 75% aluminium collar", lambda b: n(f"{k.q12(b, hedge=0.75)}[\"gbm_0.05\"]", "bn")),
        ("Q12 frontier at 10%, no policy", lambda b: n(f"{k.q12(b)}[\"gbm_0.1\"]", "bn")),
        ("2030 EBITDA, P5 / P50 / P95 (SAR m)", lambda b: " / ".join(n(f"{bb(b)}.ebitda_2030_p5_p50_p95[{i}]") for i in range(3))),
    ], "Tier 2 and Q12 (GBM)")
    policies = btable([
        (f"75% collar, capex {g / 1e3:.1f}bn", lambda b: n.cic(k.q7(b, g), "pts", "diff")),
        ("75% collar, zero capex", lambda b: n.cic(k.q7(b, 0.0), "pts", "diff")),
        ("Defer 50% above 2.0x, capex 16bn", lambda b: n.cic(k.q9(b), "pts", "diff")),
        ("Outages 0.5/yr, 12-month mean, 50% haircut, 16bn", lambda b: n.cic(k.q10(b), "pts", "diff")),
        ("Floating rates vs constant, 16bn", lambda b: n.cic(f"{k.q11(b)}.vs_constant", "pts", "diff")),
        ("50% pay-fixed swap vs unswapped, 16bn", lambda b: n.cic(f"{k.q11(b, 0.5)}.vs_unswapped", "pts", "diff")),
        (f"OU minus GBM, capex {g / 1e3:.1f}bn", lambda b: n.cic(f"{k.q5(b, g)}.diff_hat", "pts", "diff")),
        (f"Resampled corporate gap, capex {g / 1e3:.1f}bn", lambda b: f"{n(f'{k.q3(b)}.diff_diff', 'pts')} ({fmt(n.v(k.q3(b) + '.diff_lo'), 'pts')} to {fmt(n.v(k.q3(b) + '.diff_hi'), 'pts')})"),
    ], "Change in P(max L > 3.0x)")

    return f"""# Draft report (DRAFT)

DRAFT. Generated by `scripts/build_draft_report.py` from `results/credit.json`. Every number is printed with the key path it came from, in square brackets. Capex is a constant annual amount over 2026-2030; results are given across a capex grid. The 2026 guidance level, {n('base.capex_guidance_2026', 'sar')}, is a marker on that grid, not a forecast. Results are shown at three cost pass-through values side by side (Analytic methods); none of them is the base case.

## Problem and motivation

Ma'aden plans heavy capex while its earnings depend on aluminium, phosphate (DAP) and gold prices. A lender's question is how much annual capex the balance sheet can carry over 2026-2030 before net debt / EBITDA moves above a ceiling, and which policies (hedging, deferring capex, fixing rates) buy the most headroom for their cost. Leverage at 31-Dec-25 is {n('metrics.leverage', 'x')}, against management's target range of {n('base.target_low', 'x')} to {n('base.target_high', 'x')}. Covenant levels are not disclosed (FY25 FS Note 35.13), so {n('base.thresholds.high', 'x')} is treated as a management ceiling, not a covenant.

With FY25 EBITDA of {n('base.ebitda', 'sar')} held flat, leverage reaches 3.0x by 2030 at a constant capex of {n(f'{be}.breakeven_capex', 'sar')}. That falls to {n(f'{be20}.breakeven_capex', 'sar')} if EBITDA is 20% lower. Flat EBITDA is not how prices behave, so the core of the project is a simulation.

The 2026 Strait of Hormuz closure is a live example of the risk. Ma'aden's Q2-26 DAP output fell 28% year on year (`inputs/disruption_events.csv`; the release attributes it to sulfur supply and logistics), yet Q2-26 group EBITDA was {hm} year on year because DAP prices rose. The model starts from FY25, before the closure, and treats outages as a scenario overlay (Q10).

## Analytic methods

- Debt waterfall: interest on opening debt, tax at the effective rate with a zero floor, free cash flow after capex and NCI dividends, debt rolled forward. Leverage = (debt - cash - time deposits) / EBITDA. Maturities are refinanced. Breakeven capex by bisection.
- Floating share: {n('metrics.floating_share', 'pct1')} of principal reprices; sukuk and SIDF loans are fixed (FY25 FS Note 46.1.2), and no swaps were held at 31-Dec-25. Of drawn debt {n(f'{dc}.usd_share_total', 'pct1')} is in US dollars (Note 35.11, sukuk classified USD); of the floating part {n(f'{dc}.sar_share_floating', 'pct1')} is in riyals.
- Segment EBITDA = FY25 segment EBITDA + pass-through x revenue slope x (price - FY25 Pink Sheet average). Pass-through is the share of a revenue change that reaches EBITDA. 1.0 means costs are fixed, so a price fall reaches EBITDA in full.
- Pass-through cannot be estimated from the filings yet. Quarterly OLS of segment EBITDA on price x volume x FX gives aluminium {n(f'{reg}.aluminum.price_x_volume.slope')} (95% CI {n(f'{reg}.aluminum.price_x_volume.lo')} to {n(f'{reg}.aluminum.price_x_volume.hi')}, n = {n(f'{reg}.aluminum.price_x_volume.n')}), phosphate {n(f'{reg}.dap.price_x_volume.slope')} ({n(f'{reg}.dap.price_x_volume.lo')} to {n(f'{reg}.dap.price_x_volume.hi')}, n = {n(f'{reg}.dap.price_x_volume.n')}) and gold {n(f'{reg}.gold.price_x_volume.slope')} ({n(f'{reg}.gold.price_x_volume.lo')} to {n(f'{reg}.gold.price_x_volume.hi')}). So pass-through is an axis from 0.5 to 1.0, with 1.0 the fixed-cost stress. All values share the same draws, so differences across pass-through are paired. The FY25 commodity sensitivity note (FS Note 46.1.3, effect of a 10% price move on profit, other variables constant) divided by 10% of FY25 segment revenue implies pass-through of {n(f'{fil}.beta_by_segment.aluminum')} for aluminium, {n(f'{fil}.beta_by_segment.gold')} for gold and {n(f'{fil}.beta_by_segment.dap')} for phosphate (against the model's price slope: {n(f'{fil}.beta_vs_model_slope.aluminum')}, {n(f'{fil}.beta_vs_model_slope.gold')}, {n(f'{fil}.beta_vs_model_slope.dap')}). The note does not state its price or volume basis, so this filing-calibrated case is reported beside the axis, not as the base.
- Price models: zero-drift correlated GBM, and an AR(1)/Ornstein-Uhlenbeck alternative on CPI-deflated log prices with a Kendall bias correction (Q5). ADF p-values on real prices: aluminium {n(f'{fit}.aluminum.adf_p_value')}, DAP {n(f'{fit}.dap.adf_p_value')}, gold {n(f'{fit}.gold.adf_p_value')}; mean reversion is supported for aluminium only.
- Options: Black-76 zero-cost aluminium collar, floor at 90% of the forward, call strike solved so premiums match: {n(f'{o}.q7_collar.strikes_at_spot.K_call')} USD/t at the October 2026 spot (Q7). Arithmetic-average (Asian) collar priced by MC with the geometric closed form as control variate (Q8).
- Rates: Vasicek fitted to monthly SOFR. The riyal peg ties SAMA policy rates to the Fed, so SOFR carries the common factor of SAIBOR; the spread is not modeled. 5-year par swap rate {n(f'{o}.q11_rates.swap_rate_5y', 'pct')} (Q11).
- Selection: Kim-Nelson fully sequential selection and subset selection over 18 policy configurations, 1-point indifference zone. The capex frontier is the largest constant capex whose 95% upper confidence bound on breach probability is at or below the limit (sample average approximation).

## Simulation algorithms

- Common random numbers: one pre-drawn array of standard normals is used for every capex level, policy and pass-through value. Antithetic pairs: CIs come from pair means. Seed {n('stochastic.seed', 'raw')}; {n('passthrough.n_paths')} paths for Tier 2 and {n(f'{q12}.n_paths')} for the frontier. A proportion with zero hits gets the rule-of-three upper bound 3/(n/2), counting antithetic pairs.
- Variance reduction at equal n (Q13, pass-through 1.0): antithetic VRF {n(f'{vr_ag}.variance_reduction_factor')} at guidance capex but {n(f'{vr_a0}.variance_reduction_factor')} in the zero-capex tail; CRN {n(f'{vr_crn}.variance_reduction_factor')} on a 500m capex step; geometric control variate {n(f'{vr_cv}.variance_reduction_factor')}. Cross-entropy importance sampling at zero capex: SE ratio {n(f"{k.q4('0.75')}.se_ratio_crude_over_is")} at pass-through 0.75 and {n(f"{k.q4('1.00')}.se_ratio_crude_over_is")} at 1.0. At 0.5 the crude estimator sees no breach; multi-level cross-entropy puts the probability below one in a million, a Gaussian-tail property of a linear model rather than a credit number.
- Path-dependent policies run year by year: deferral uses last year's leverage, and backlog unspent at 2030 is reported. Outages are compound Poisson, pre-drawn at unit scale so a parameter change moves the same events.
- Validation: rolling-origin backtest of 12-month P5-P95 bands, refit monthly on 10-year windows (Q6). The frontier is re-estimated on a fresh seed stream and at doubled n.

## Primary results and impact

1. The answer depends on pass-through more than on any policy.

{headline}

The zero-capex breach probability is a cost assumption. The paired difference between pass-through 1.0 and 0.5 at zero capex is {n.ci('passthrough.zero_capex_paired_diff_high', 'pts', 'diff')}. At 1.0, two independent 1M-path runs give {n.cic(f'{edge}[0].constant_rate')} and {n.cic(f'{edge}[1].constant_rate')}; with DAP volatility set to zero it is {n.cic(f'{vol}.dap_sigma_zero')}. The curves cross near the top of the grid: at {fmt(n.v(f'{bb("1.00")}.capex_grid.high[{last}].capex'), 'bn')} breach is {n.cic(f'{bb("0.50")}.capex_grid.high[{last}]')} at 0.5 against {n.cic(f'{bb("1.00")}.capex_grid.high[{last}]')} at 1.0, because lower pass-through also removes the upside that rescues high-capex paths.

2. Policies, at the same three pass-through values.

{policies}

Deferral cuts breach most where it is used most, and costs EBITDA: at 16bn and pass-through 1.0 it forgoes {n(f"{k.q9('1.00')}.ebitda_forgone_per_year.mean", 'sar')} a year and leaves a mean backlog of {n(f"{k.q9('1.00')}.mean_backlog_2030", 'sar')} at 2030. Collars change little: the floor sits at 90% of the forward on 75% of aluminium volume, and DAP is not hedged. At zero capex and pass-through 1.0, setting aluminium volatility to zero gives {n.cic(f'{vol}.aluminum_sigma_zero')} and setting DAP volatility to zero gives {n.cic(f'{vol}.dap_sigma_zero')}, against {n.cic(f'{vol}.all_volatile')} with all three volatile. An Asian collar protects less than a European one: {n(f'{q8}.vs_euro_diff', 'pts')} at 16bn, 75% hedge (pass-through 1.0). Year-long outages, the length of the Red Sea and Hormuz episodes, are the largest effect in the outage grid; the grid's frequencies are not calibrated, and lost volume is costed at full revenue.

3. Sensitivities (Tier 2, 5% limit, frontier at the UCB). Gold held at pass-through 1.0: {', '.join(f"{float(b):.2f} -> {n(f'{sens}.gold_beta_1.by_beta[\"{b}\"].frontier.high[\"0.05\"].s_star_ucb', 'bn')}" for b in BETAS)}. Start from 2026 prices instead of FY25 averages: {', '.join(f"{float(b):.2f} -> {n(f'{sens}.start_prices_2026.by_beta[\"{b}\"].frontier.high[\"0.05\"].s_star_ucb', 'bn')}" for b in BETAS)}. Severance fee as a fixed charge: {', '.join(f"{float(b):.2f} -> {n(f'{sens}.severance_fixed.by_beta[\"{b}\"].frontier.high[\"0.05\"].s_star_ucb', 'bn')}" for b in BETAS)}. Filing-calibrated pass-through (Note 46.1.3): zero-capex breach {n.cic(f'{fil}.block.zero_capex.high')}, frontier at 5% {k.frontier_range_at(fil + '.block', '0.05')}, at 10% {k.frontier_range_at(fil + '.block', '0.1')}.

4. Model risk. At zero capex and pass-through 1.0, P(max L > 3.0x) is {n.cic(f"{k.q5('1.00', 0.0)}.p_gbm")} under GBM and {n.cic(f"{k.q5('1.00', 0.0)}.p_ou_hat")} under OU. Rolling 12-month GBM bands cover realized aluminium prices {n.ci(f'{bt}.aluminum.full.gbm', 'pct', 'coverage')}, DAP {n.ci(f'{bt}.dap.full.gbm', 'pct', 'coverage')}, gold {n.ci(f'{bt}.gold.full.gbm', 'pct', 'coverage')}, against a 90% target. A fit ending 2019 left DAP inside its GBM band in {n(f'{o}.q6_backtest.fit_on_pre_2020.dap.share_months_inside_gbm', 'pct')} of 2020-22 months.

Impact: at every pass-through tested, 2026 guidance capex held constant is above the 10% frontier, with or without the policies tested. At a 5% limit with no policy, the frontier is {n(f"{k.q12('1.00')}[\"gbm_0.05\"]", 'bn')} at pass-through 1.0, {n(f"{k.q12('0.75')}[\"gbm_0.05\"]", 'bn')} at 0.75 and {n(f"{k.q12('0.50')}[\"gbm_0.05\"]", 'bn')} at 0.5. Which applies depends on how far input costs move with product prices, which the filings do not yet show. That cost split is the most valuable next input.

Figures: `results/figures/credit_passthrough.png`, `credit_passthrough_regression.png`, `q12_frontier.png`, `q9_deferral.png`, `q10_disruption.png`, `credit_frontier_by_passthrough.png`, `q5_ou_vs_gbm.png`, `q6_coverage.png`, `q13_variance_reduction.png`; pass-through 0.50 and 0.75 versions under `results/figures/beta_0.50/` and `beta_0.75/`.

## Further work

- Source the cost-of-sales split (sulphur, ammonia, alumina, power) from the FY25 notes and replace the pass-through axis with an estimate.
- New-capacity EBITDA from a project capex schedule; capex is a constant amount today.
- H1-26 balance sheet and covenant terms (covenants are not disclosed in the FY25 statements).
- SAIBOR history in place of the SOFR proxy; implied volatility or forward curves for the collar.
- A cost of hedging under P (fees, margin, credit charge): with zero drift and none of these, hedging is modeled as free, so selection cannot rank hedge ratios on cost.
"""


SLIDES = [
    ("The question", "How much constant capex can Ma'aden carry to 2030 before net debt / EBITDA passes 3.0x?", "credit_breakeven.png"),
    ("Flat EBITDA hides the risk", "Deterministic breakevens look comfortable; price paths do not.", "credit_mc_breach_vs_capex.png"),
    ("Costs decide the answer", "Zero-capex breach goes from about 5% to near zero as pass-through falls from 1.0 to 0.5.", "credit_passthrough.png"),
    ("The data cannot pick a pass-through", "Six quarters give intervals that contain both 0.5 and 1.0.", "credit_passthrough_regression.png"),
    ("Collars buy little", "A 75% aluminium collar moves the frontier by a few hundred million at most.", "q12_frontier.png"),
    ("Deferral trades EBITDA for headroom", "Deferral cuts breach most at high capex and leaves a backlog past 2030.", "q9_deferral.png"),
    ("Outages: material at the historical rate, severe as a stress", "At the rate history supports, year-long outages add several points at 16bn; one every two years is a stress scenario.", "q10_disruption.png"),
    ("Calibration and price model move the answer as much as policy", "Annual-scale volatility and correlation lower the frontier; the base understates joint downside, as the backtest shows.", "q5_ou_vs_gbm.png"),
    ("What a lender needs to know", "Which pass-through is Ma'aden's? The frontier moves by billions with it, more than any policy moves it.", "credit_frontier_by_passthrough.png"),
]


def slide_support(c):
    """One support line per slide, with numbers at the three pass-through values. Returns (plain, cited) pairs."""
    k = Keys(c)
    n, g = k.n, k.g
    tri = lambda f, kind: " / ".join(fmt(n.v(f(b)), kind) for b in BETAS)
    cite = lambda f: ", ".join(f"`{f(b)}`" for b in BETAS)
    rows = [
        (f"Leverage at 31-Dec-25 {fmt(n.v('metrics.leverage'), 'x')}; flat-EBITDA breakeven {fmt(n.v(n.find('breakeven', scenario='flat', threshold=3.0) + '.breakeven_capex'), 'bn')} a year.",
         f"`metrics.leverage`, `{n.find('breakeven', scenario='flat', threshold=3.0)}.breakeven_capex`"),
        (f"P(max L > 3.0x) at {g / 1e3:.1f}bn a year, pass-through 0.50 / 0.75 / 1.00: {tri(lambda b: k.hl(b) + '.p', 'pct1')}.", cite(k.hl)),
        (f"Zero-capex P(max L > 3.0x), 0.50 / 0.75 / 1.00: {tri(lambda b: f'{bb(b)}.zero_capex.high.p', 'pct')}.",
         cite(lambda b: f"{bb(b)}.zero_capex.high")),
        ("Aluminium " + fmt(n.v("passthrough_regression.segments.aluminum.price_x_volume.slope"), "num") + " ("
         + fmt(n.v("passthrough_regression.segments.aluminum.price_x_volume.lo"), "num") + " to "
         + fmt(n.v("passthrough_regression.segments.aluminum.price_x_volume.hi"), "num") + "); phosphate "
         + fmt(n.v("passthrough_regression.segments.dap.price_x_volume.slope"), "num") + " ("
         + fmt(n.v("passthrough_regression.segments.dap.price_x_volume.lo"), "num") + " to "
         + fmt(n.v("passthrough_regression.segments.dap.price_x_volume.hi"), "num") + "). FY25 sensitivity note implies phosphate "
         + fmt(n.v("passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.dap"), "num") + ", aluminium "
         + fmt(n.v("passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.aluminum"), "num") + ", gold "
         + fmt(n.v("passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.gold"), "num") + " (phosphate figure covers only part of segment revenue; decision 58).",
         "`passthrough_regression.segments`, `passthrough.sensitivity.filing_note_46_1_3.beta_by_segment`"),
        (f"Frontier at 5%, no policy vs 75% collar, 0.50 / 0.75 / 1.00: {tri(lambda b: k.q12(b) + '["gbm_0.05"]', 'bn')} vs {tri(lambda b: k.q12(b, hedge=0.75) + '["gbm_0.05"]', 'bn')}. {k.none_note(False)}",
         cite(lambda b: k.q12(b) + '["gbm_0.05"]') + f", `{k.POOL}`, `{k.FLOOR}`"),
        (f"Defer 50% above 2.0x at 16bn, change in breach 0.50 / 0.75 / 1.00: {tri(lambda b: k.q9(b) + '.diff', 'pts')}.", cite(lambda b: k.q9(b) + ".diff")),
        (f"16bn, 12-month mean, 50% haircut, 0.50 / 0.75 / 1.00. History rate {n.v('overnight.q10_disruption.lambda_history'):.3f} a year: {tri(lambda b: k.q10h(b) + '.diff', 'pts')}. Stress, 0.5 a year: {tri(lambda b: k.q10(b) + '.diff', 'pts')}.",
         cite(lambda b: k.q10h(b) + ".diff") + ", " + cite(lambda b: k.q10(b) + ".diff")),
        (f"5% frontier at pass-through 0.75: monthly calibration {fmt(n.v(k.q12('0.75') + '[\"gbm_0.05\"]'), 'bn')}, annual-scale {fmt(n.v(k.q12a('0.75') + '[\"gbm_0.05\"]'), 'bn')}, mean-reverting {fmt(n.v(k.q12('0.75') + '[\"ou_0.05\"]'), 'bn')}. DAP band coverage {fmt(n.v('overnight.q6_backtest.rolling.dap.full.gbm.coverage'), 'pct1')} vs 90% target.",
         f"`{k.q12('0.75')}`, `{k.q12a('0.75')}`, `overnight.q6_backtest.rolling.dap.full.gbm`"),
        (f"Frontier at 5%, monthly to annual-scale calibration, 0.50 / 0.75 / 1.00: {' / '.join(fmt(n.v(k.q12a(b) + '[\"gbm_0.05\"]'), 'bn') + ' to ' + fmt(n.v(k.q12(b) + '[\"gbm_0.05\"]'), 'bn') for b in BETAS)}. "
         f"Frontier at 10%, no policy, 0.50 / 0.75 / 1.00: {tri(lambda b: k.q12(b) + '["gbm_0.1"]', 'bn')}; Note 46.1.3 case {fmt(n.v('overnight.q12_optimize__filing.frontier[0]["gbm_0.1"]'), 'bn')}; guidance {g / 1e3:.1f}bn. {k.none_note(False)} "
         f"At FY25 actual capex ({fmt(n.v('passthrough.named_capex.by_beta["1.00"].ramp_off.fy25_actual.capex'), 'bn')}) breach is {tri(lambda b: f'passthrough.named_capex.by_beta["{b}"].ramp_off.fy25_actual.any_year_high.p', 'pct1')}.",
         cite(lambda b: k.q12(b) + '["gbm_0.1"]') + f", `{k.POOL}`, `{k.FLOOR}`, `overnight.q12_optimize__filing.frontier[0][\"gbm_0.1\"]`, " + cite(lambda b: f'passthrough.named_capex.by_beta["{b}"].ramp_off.fy25_actual.any_year_high')),
    ]
    return rows


def slides(c):
    support = slide_support(c)
    out = ["# Slides outline (DRAFT)", "", f"{len(SLIDES)} slides, one claim and one figure each. Built by `scripts/build_slides.py` into `slides/presentation.pptx`. Numbers carry their credit.json key path; slide figures are at pass-through 1.0 unless named.", ""]
    for i, ((title, claim_, fig), (s, keys)) in enumerate(zip(SLIDES, support), 1):
        out += [f"## {i}. {title}", "", f"- Claim: {claim_}", f"- Figure: `results/figures/{fig}`", f"- Support: {s}", f"- Keys: {keys}", ""]
    return "\n".join(out)


def main():
    c = json.loads((ROOT / "results" / "credit.json").read_text())
    (ROOT / "docs" / "draft_report.md").write_text(text(c), encoding="utf-8", newline="\n")
    (ROOT / "docs" / "slides_outline.md").write_text(slides(c), encoding="utf-8", newline="\n")
    print("wrote docs/draft_report.md and docs/slides_outline.md")


if __name__ == "__main__":
    main()
