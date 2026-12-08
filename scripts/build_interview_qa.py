"""Generate docs/interview_qa.md from results/credit.json. Numbers are read, never typed."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.inputs import Assumptions  # noqa: E402


def _core_items(c):
    b, m, s = c["base"], c["metrics"], c["stochastic"]
    rs = c["rate_sensitivity_vs_filing"]["31-Dec-25"]
    dc = c["debt_currency"]
    a = Assumptions()
    ext = {"pif_stake": a.num("pif_stake", "31-Dec-25"), "moodys_issuer_rating": a.str("moodys_issuer_rating", "06-Feb-2025"),
           "moodys_standalone": a.str("moodys_standalone", "06-Feb-2025")}
    th = b["thresholds"]
    low, high = th["low"], th["high"]
    be = {(r["scenario"], r["threshold"]): r for r in c["breakeven"]}
    flat, down10, down20 = be[("flat", high)], be[("minus10", high)], be[("minus20", high)]
    fg = {r["scenario"]: r for r in c["funding_gap"]["breakeven"]}
    wall = next(r for r in c["maturities"] if r["year"] == "2030")
    guide = b["capex_guidance_2026"]
    head = {(h["threshold"], h["capex_label"]): h for h in s["headline"]}
    h3 = head[(high, "2026 guidance")]
    p = s["ebitda_percentiles"]
    sd = s["one_year_ebitda_sd_first_order"]
    gap = s["funding_gap_at_guidance"]
    ceiling = f"{b['target_high']:g}x"
    target = f"{b['target_low']:g}-{b['target_high']:g}x"
    return [
        ("Why Ma'aden?",
         f"It is spending almost as much as it earns: 2026 capex guidance is SAR {guide:,.0f}m against FY25 EBITDA of SAR {b['ebitda']:,.0f}m. "
         f"EBITDA means earnings before interest, tax, depreciation and amortization, a rough measure of operating cash. "
         f"That makes the debt capacity question real even though leverage looks low today.",
         "guidance / EBITDA", "capex_guidance_2026 (FY26); group_ebitda (FY25)"),
        ("What does your model do, in one sentence?",
         f"It rolls debt forward each year from 2026 to 2030, from the audited 31-Dec-25 balance sheet, and finds the constant annual capex at which leverage crosses a chosen level. "
         f"Leverage here is net debt divided by EBITDA. It starts at {m['leverage']:.2f}x.",
         "D_t = D_(t-1) - FCF_t; L_t = (D_t - cash - TD) / EBITDA",
         "total_borrowings, cash_and_equivalents, time_deposits (31-Dec-25); group_ebitda, effective_interest_rate, tau_eff, da_total, dividends_to_nci_fy25 (FY25)"),
        ("How do you define net debt, and why leave leases out?",
         f"Net debt is borrowings of {b['borrowings']:,.2f} less cash of {b['cash']:,.2f} and time deposits of {b['time_deposits']:,.2f}, which gives SAR {m['net_debt']:,.2f}m. "
         f"I leave out leases because that is the company's own definition, so I can tie to its reported leverage. "
         f"With leases of {b['leases']:,.2f} added, leverage moves from {m['leverage']:.3f}x to {m['leverage_incl_leases']:.3f}x, so the choice does not change the story.",
         "borrowings - cash - time deposits", "total_borrowings, cash_and_equivalents, time_deposits, lease_liabilities (31-Dec-25)"),
        (f"Why {high}x? Is that a covenant?",
         f"No. {ceiling} is the top of management's {target} target range, so it is a management ceiling. "
         f"A covenant is a limit in a loan agreement that can trigger default. The FY25 statements say certain borrowings carry financial covenants and that the group complied at 31-Dec-25, but they do not give the levels, so I cannot test one. "
         f"The {low}x line is my own earlier warning level inside that range.",
         "policy input, not derived", "target_nd_ebitda_low, target_nd_ebitda_high (policy); credit_threshold (ANALYST); covenants_disclosed (FY25), FY25 FS Note 35.13 p.184"),
        ("How much can EBITDA fall before leverage hits those levels?",
         f"On today's net debt, EBITDA would have to fall {100 * m['ebitda_cushion']['low']:.1f}% to reach {low}x and {100 * m['ebitda_cushion']['high']:.1f}% to reach {high}x. "
         f"That is a large cushion, but it holds debt still. The capex programme is what erodes it, which is why the waterfall matters more than the static number.",
         "1 - ND / (x * EBITDA)", "net debt rows; group_ebitda (FY25); credit_threshold"),
        ("What is your main result?",
         f"With EBITDA flat at FY25, Ma'aden can carry about SAR {flat['breakeven_capex']:,.0f}m of capex a year through 2030 before end-2030 leverage passes {high}x. "
         f"At the {low}x level, that falls to SAR {be[('flat', low)]['breakeven_capex']:,.0f}m. "
         f"I call this the breakeven capex: the spending level where leverage just crosses the line.",
         f"bisection on capex for L_2030 > x, flat EBITDA", "waterfall rows; credit_threshold; credit_ebitda_multiplier (flat)"),
        ("What happens at the 2026 guidance level?",
         f"2026 capex guidance of SAR {guide:,.0f}m sits about {5 * round(20 * (1 - guide / flat['breakeven_capex'])):.0f}% below the {high}x breakeven of SAR {flat['breakeven_capex']:,.0f}m. "
         f"The guidance covers 2026 only, so I compare it with the breakeven rather than project it forward as if it were the plan.",
         "1 - guidance / breakeven", "capex_guidance_2026 (FY26); breakeven (flat)"),
        ("What if EBITDA comes in lower?",
         f"A 10% lower EBITDA cuts the {high}x breakeven to SAR {down10['breakeven_capex']:,.0f}m and a 20% lower EBITDA cuts it to SAR {down20['breakeven_capex']:,.0f}m. "
         f"Both are below the SAR {guide:,.0f}m 2026 guidance, so at those EBITDA levels spending at the guidance rate every year would breach the ceiling by 2030.",
         "same bisection with EBITDA x multiplier", "credit_ebitda_multiplier (minus10, minus20); waterfall rows"),
        ("How comfortable is interest cover?",
         f"EBITDA covers interest on borrowings {m['interest_cover_borrowings']:.2f} times, or {m['interest_cover_finance_cost']:.2f} times on total finance cost, which includes other finance charges. "
         f"Interest cover is simply how many times operating earnings pay the interest bill. It is comfortable today, but debt rises in the capex scenarios.",
         "EBITDA / interest", "group_ebitda; interest_expense_borrowings; finance_cost (FY25)"),
        ("How exposed is Ma'aden to interest rates?",
         f"About {100 * m['floating_share']:.1f}% of principal is floating, meaning its rate resets with the market; the fixed part is the sukuk (Islamic bonds) and the SIDF loans, per the FY25 interest rate risk note. "
         f"A {b['shock_bp']:.0f} bp rise, where 100 bp is one percentage point, costs about SAR {m['rate_shock_cost']:,.1f}m a year on today's principal. "
         f"Ma'aden's own disclosure says SAR {rs['filing']:,.1f}m, which is more than 1% of even total principal ({rs['all_principal_year_end']:,.1f}), so it must use a basis beyond year-end debt that the note does not state. "
         f"It lowers the flat {high}x breakeven from {flat['breakeven_capex']:,.0f} to {flat['breakeven_capex_shock_floating']:,.0f}. "
         f"By currency, {100 * dc['usd_share_total']:.0f}% of drawn debt is in US dollars, including the sukuk, and of the floating part {100 * dc['sar_share_floating']:.0f}% is in riyals and {100 * dc['usd_share_floating']:.0f}% in dollars.",
         "floating share = 1 - fixed-rate borrowings / principal; cost = share * principal * shock; currency split from Note 35.11 drawdowns",
         "fixed_rate_borrowings, rate_sens_100bp_filing (FY25 FS Note 46.1.2 p.192), debt_principal_total (31-Dec-25); credit_rate_shock_bp (ANALYST); debt_ccy_usd_m, debt_ccy_currency (FY25 FS Note 35.11 p.183)"),
        ("Does Ma'aden hedge that with interest rate swaps?",
         "An interest rate swap (IRS) exchanges floating payments for fixed ones. Not at the moment: the FY25 statements say swaps were used in prior periods but none were held at 31 December 2025. "
         "So the whole variable-rate share is open to rates, and the pay-fixed swap in the simulation is a policy Ma'aden could add, not one it has.",
         "not modeled as held; Q11 tests adding one", "interest_rate_swaps_held (FY25 FS Note 46.1.2 p.192)"),
        ("Tell me about the 2030 maturity wall.",
         f"SAR {wall['principal']:,.2f}m, or {100 * wall['share']:.1f}% of principal, falls due in 2030, the largest single year in the schedule. A maturity wall is a year where a lot of debt comes due at once. "
         f"My model assumes it is refinanced, so it changes nothing in the debt path; refinancing risk is shown beside the model, not inside it.",
         "2030 principal / total principal", "debt_maturity_principal (2030); debt_principal_total (31-Dec-25)"),
        ("Could it actually fund this? What about liquidity?",
         f"Liquidity is SAR {m['liquidity']:,.2f}m: cash, time deposits and undrawn committed facilities. With no new facilities and flat EBITDA, the cumulative deficit uses that up at about SAR {fg['flat']['capex']:,.0f}m of capex a year, slightly before the {high}x breakeven of {flat['breakeven_capex']:,.0f}. "
         f"So at flat EBITDA, funding runs out just before the ceiling; in the x0.9 and x0.8 cases the ceiling comes first. That result counts all cash as usable, so it is lenient.",
         "cumulative deficit = D_t - D_0, flag when above cash + TD + undrawn", "undrawn_facilities, cash_and_equivalents, time_deposits (31-Dec-25); waterfall rows"),
        ("What does the Monte Carlo add?",
         f"It runs the same waterfall on {s['n_paths']:,} simulated price paths for aluminium, DAP fertilizer and gold instead of one flat EBITDA. "
         f"At guidance capex, leverage goes above {high}x in at least one year on {100 * h3['any_year']['p']:.1f}% of paths, 95% CI {100 * h3['any_year']['lo']:.1f}% to {100 * h3['any_year']['hi']:.1f}%. "
         f"I use it to compare capex levels, not as real-world odds, because the interval measures sampling error only.",
         "p_hat +/- 1.96 s / sqrt(n/2), s = std of antithetic pair means", "sim_n_paths, sim_seed, credit_mc_ci_z; prices_monthly.csv; waterfall rows"),
        ("Isn't that probability too high? How do you defend it?",
         f"I would not defend the level. Simulated 2030 EBITDA ranges from {p['p5'][-1]:,.0f} to {p['p95'][-1]:,.0f} at the 5th and 95th percentiles, because price shocks never fade and costs never adjust. "
         f"DAP is the largest driver, about SAR {sd['dap']:,.0f}m of one-year EBITDA standard deviation against {sd['aluminum']:,.0f} for aluminium and {sd['gold']:,.0f} for gold. "
         f"The slope against capex is more reliable than the level, and fixing those assumptions is the next step.",
         "sensitivity * P_0 * sigma (first order)", "al/dap/gold production and realized price, segment EBITDA (FY25); prices_monthly.csv"),
        ("How does the +100 bp shock on floating debt differ from shocking all debt?",
         f"Shocking all debt gives a {high}x breakeven of {flat['breakeven_capex_shock_all_debt']:,.0f}, and shocking only the floating share gives {flat['breakeven_capex_shock_floating']:,.0f}. "
         f"The gap exists because only {100 * m['floating_share']:.1f}% of debt reprices, so the blended rate moves from {100 * b['r']:.2f}% to {100 * b['r_shock_floating']:.2f}%, not to {100 * b['r_shock_all']:.2f}%.",
         "r + floating share * shock", "effective_interest_rate (FY25); floating share rows; credit_rate_shock_bp"),
        ("What about PIF support and the rating gap, Baa1 versus baa3?",
         f"PIF is the Public Investment Fund, Saudi Arabia's sovereign wealth fund. It owned {100 * ext['pif_stake']:.2f}% of Ma'aden at 31-Dec-25 per the FY25 statements. "
         f"Moody's rates Ma'aden {ext['moodys_issuer_rating']} with a standalone credit assessment of {ext['moodys_standalone']}; as reported on Argaam in February 2025, the uplift reflects a strong likelihood of support from PIF and the government in distress. I have not read the Moody's report itself or checked for later actions. "
         "My model gives no credit for support: it is a standalone cash view, so it speaks to the baa3 part, not the Baa1.",
         "not modeled", "pif_stake (31-Dec-25), FY25 FS p.174; moodys_issuer_rating, moodys_standalone (06-Feb-2025), Argaam (secondary report of the Moody's action)"),
        ("What does the model ignore?",
         "In the base it ignores EBITDA from new capacity, which is conservative because capex adds debt but earns nothing inside the horizon. A switchable Phosphate 3 ramp with an assumed capacity is reported as a sensitivity. "
         "It also ignores refinancing risk, new facilities, dividends to Ma'aden's own shareholders, joint venture spending, swaps, sovereign support, and any management response such as cutting capex. It uses the audited FY25 balance sheet; the unaudited H1-26 interim is a labelled sensitivity.",
         "scope statement", "docs/decisions.md sections 21, 23, 24"),
        ("Why should I trust your numbers?",
         "Every input sits in one file with its source and page, the code has no hard-coded financial numbers, and tests pin each published result. The same seed gives the same results every run. "
         "The limits are that I have not machine-recalculated the Excel file in a spreadsheet engine, and the extracted inputs still need a check against the PDFs.",
         "repo controls", "inputs/assumptions.csv; tests/; TIER1_REPORT.md"),
        ("What would you do next?",
         "First, move to the H1-26 balance sheet and source covenant terms and the sovereign support case. Then add EBITDA from new capacity with a capex schedule by project, since a flat number is my weakest input. "
         "Then I would replace permanent price shocks with a mean-reverting price model if the data supports it, and add input costs that move with DAP.",
         "plan, no numbers", "maaden-build-plan.md"),
    ]


def _row(rows, **match):
    hits = [r for r in rows if all(r.get(k) == v for k, v in match.items())]
    assert len(hits) == 1, match
    return hits[0]


def _ci(d, key="p"):
    return f"{100 * d[key]:.1f}% [{100 * d['lo']:.1f}, {100 * d['hi']:.1f}]"


def _pts(d, key="diff"):
    return f"{100 * d[key]:+.2f} pts [{100 * d['lo']:+.2f}, {100 * d['hi']:+.2f}]"


def overnight_items(c):
    """Q2-Q12 results. Each answer names the credit.json key it reads."""
    o, g = c["overnight"], c["base"]["capex_guidance_2026"]
    q2 = {r["capex"]: r for r in o["q2_tail"]["rows"]}
    q3 = _row(o["q3_corporate"]["rows"], capex=g)
    pool = c["joint_confidence"]["zero_capex_beta_1_pooled_1m"]["constant_rate"]
    floor5 = c["passthrough"]["sensitivity"]["segment_ebitda_floor"]["by_beta"]["1.00"]["frontier"]["high"]["0.05"]["s_star_ucb"]
    q4 = o["q4_importance"]["rows_x3"][0]
    q4lo = o["q4_importance__beta0.50"]["rows_x3"][0]
    q5 = {r["capex"]: r for r in o["q5_ou"]["rows"]}
    fit = o["q5_ou"]["fit"]["hat"]["params"]
    bt = o["q6_backtest"]["rolling"]
    q7 = _row(o["q7_collar"]["gbm"]["rows"], capex=g, ratio=0.75)
    q8 = _row(o["q8_asian"]["rows"], capex=16000.0, ratio=0.75)
    q9 = _row(o["q9_deferral"]["rows"], capex=16000.0, trigger=2.0, defer=0.5, roic=0.1)
    q10 = _row(o["q10_disruption"]["rows"], capex=16000.0, mean_months=6.0, haircut=0.5, law="exponential", **{"lambda": 0.5})
    q11 = o["q11_rates"]
    q11r = _row(q11["rows"], capex=16000.0, swap_share=0.5)
    q12 = o["q12_optimize"]
    f0 = _row(q12["frontier"], hedge=0.0, trigger=None, defer=0.0, swap=0.0)
    fh = _row(q12["frontier"], hedge=0.75, trigger=None, defer=0.0, swap=0.0)
    edge = q12["zero_capex_no_policy_large_sample"]
    vol = q12["zero_capex_breach_by_volatility_source"]
    feas = lambda v: "infeasible" if v is None else f"SAR {v:,.0f}m"
    return [
        ("How bad is the tail, not just the probability?",
         f"The 95th percentile of peak leverage is {q2[0.0]['covenant_level_q95_max_L']:.2f}x at zero capex and {q2[16000.0]['covenant_level_q95_max_L']:.1f}x at 16bn. "
         f"Expected shortfall of 2030 leverage is infinite at every capex because some paths have EBITDA at or below zero, so I report a capped version.",
         "order-statistic VaR and ES", "overnight.q2_tail.rows"),
        ("Does holding the corporate cost gap fixed matter?",
         f"Resampling the five observed quarterly gaps adds {100 * q3['diff_diff']:+.2f} pts [{100 * q3['diff_lo']:+.2f}, {100 * q3['diff_hi']:+.2f}] to breach probability at guidance capex. It is significant but small, and five quarters is a thin sample.",
         "paired CRN difference", "overnight.q3_corporate.rows"),
        ("How do you estimate a probability near 5% precisely?",
         f"Importance sampling with a cross-entropy mean shift: at zero capex it gives {_ci(q4['is'])} with an SE {q4['se_ratio_crude_over_is']:.2f} times smaller than crude MC at the same n, and an effective sample size of {q4['is']['effective_sample_size']:,.0f}. "
         f"It fails at pass-through 0.5, where breaches are so rare that the shift is fitted to almost nothing: the effective sample size is {q4lo['is']['effective_sample_size']:.0f} and the mean weight is {q4lo['is']['mean_weight']:.2f} instead of 1. "
         f"There I rely on crude Monte Carlo with the rule-of-three bound, below {100 * q4lo['crude']['hi']:.3f}%.",
         "likelihood-ratio weighting", "overnight.q4_importance.rows_x3"),
        ("Is GBM the right price model?",
         f"Not obviously. On CPI-deflated prices ADF rejects a unit root for aluminium (p = {fit['aluminum']['adf_p_value']:.3f}), is borderline for DAP ({fit['dap']['adf_p_value']:.3f}) and does not for gold ({fit['gold']['adf_p_value']:.2f}). "
         f"Under OU with the Kendall-corrected fit, breach at zero capex is {_ci(q5[0.0]['p_ou_c'])} ({_ci(q5[0.0]['p_ou_hat'])} with the raw fit) against {_ci(q5[0.0]['p_gbm'])} under GBM, so model risk is as large as any policy effect.",
         "AR(1) with Kendall correction; exact OU step", "overnight.q5_ou"),
        ("Did you backtest the price bands?",
         f"Yes, rolling 10-year fits, 12 months ahead. GBM P5-P95 bands cover aluminium {100 * bt['aluminum']['full']['gbm']['coverage']:.0f}%, DAP {100 * bt['dap']['full']['gbm']['coverage']:.0f}% and gold {100 * bt['gold']['full']['gbm']['coverage']:.0f}% of outcomes against a 90% target; Newey-West CIs are wide because the windows overlap.",
         "coverage of realized prices", "overnight.q6_backtest.rolling"),
        ("Would hedging aluminium help?",
         f"A little. A 75% zero-cost collar (floor 90%, call at {o['q7_collar']['strikes_at_spot']['call_ratio']:.3f} x F) changes breach at guidance capex by {_pts(q7)}. "
         f"Under zero-drift GBM its expected P&L is zero by construction, so the benefit is purely tail shaping.",
         "Black-76, premiums matched", "overnight.q7_collar"),
        ("Why not an average-price collar?",
         f"Averaging lowers both premiums, but the hedge then pays on a smoother price and protects less: versus the European collar it adds {100 * q8['vs_euro_diff']:+.2f} pts of breach at 16bn. Pricing used a geometric control variate with SE about {o['q8_asian']['cv_se_ratio_put']:.0f} times smaller.",
         "MC with geometric control variate", "overnight.q8_asian"),
        ("What about deferring capex when leverage rises?",
         f"Deferring 50% of capex once leverage passes 2.0x changes breach at 16bn by {_pts(q9)}, at SAR {q9['ebitda_forgone_per_year']['mean']:,.0f}m a year of forgone EBITDA (ROIC 10% assumption), and leaves SAR {q9['mean_backlog_2030']:,.0f}m unspent at 2030.",
         "trigger on lagged leverage, backlog", "overnight.q9_deferral"),
        ("What if exports are disrupted?",
         f"In a severe scenario (0.5 outages a year, 6-month mean, 50% volume lost) breach rises {_pts(q10)} at 16bn. The grid is a scenario grid, not a calibrated frequency; historical event citations are still to do.",
         "compound Poisson outages", "overnight.q10_disruption"),
        ("Is floating-rate exposure a big deal?",
         f"No. With Vasicek fitted to SOFR as a SAIBOR proxy, the 5-year swap rate is {100 * q11['swap_rate_5y']:.2f}%, and swapping half the floating debt changes breach at 16bn by {_pts(q11r['vs_unswapped'])}. Rate risk is small next to commodity risk.",
         "Vasicek closed-form par swap", "overnight.q11_rates"),
        ("So how much capex can Ma'aden carry?",
         f"Under this model, very little at a strict limit. At zero capex the no-policy breach probability is {100 * edge[0]['constant_rate']['p']:.2f}% [{100 * edge[0]['constant_rate']['lo']:.2f}, {100 * edge[0]['constant_rate']['hi']:.2f}] on 1M paths, so with a 5% limit and the upper-bound rule the frontier is {feas(f0['gbm_0.05'])}; a 75% collar makes it {feas(fh['gbm_0.05'])}. "
         f"That infeasibility is a knife-edge, not a verdict: pooled over both runs the breach is {100 * pool['p']:.2f}% [{100 * pool['lo']:.2f}, {100 * pool['hi']:.2f}], {pool['gap_to_limit_pts']:.2f} points over the limit, and flooring each segment's EBITDA at zero gives a 5% frontier of {feas(floor5)}. "
         f"At 10% the no-policy frontier is {feas(f0['gbm_0.1'])}. The driver is DAP volatility through fixed costs: with DAP volatility zero the zero-capex breach is {100 * vol['dap_sigma_zero']['p']:.1f}%. That is a model-risk caveat, not a verdict on the company.",
         "s* = max capex with UCB95 <= limit; KN selection", "overnight.q12_optimize"),
    ]


def qa_items(c):
    return _core_items(c) + overnight_items(c)


def main():
    c = json.loads((ROOT / "results" / "credit.json").read_text())
    items = qa_items(c)
    lines = ["# Interview Q&A: JPMorgan Global Corporate Banking", "",
             "Generated by `scripts/build_interview_qa.py` from `results/credit.json`. SAR m unless stated. Source rows are `key (period)` in `inputs/assumptions.csv`. NOT_FILLED means the fact is not sourced in this repo.", ""]
    for i, (q, a, formula, source) in enumerate(items, 1):
        lines += [f"## {i}. {q}", "", a, "", f"- Formula: {formula}", f"- Source: {source}", ""]
    (ROOT / "docs" / "interview_qa.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"wrote docs/interview_qa.md ({len(items)} questions)")


if __name__ == "__main__":
    main()
