"""Deterministic credit core: FY25 credit metrics and the 2026-2030 annual debt waterfall (SAR m)."""
import numpy as np

from src.financials import leverage
from src.inputs import Assumptions

BP_PER_UNIT = 10_000.0  # unit conversion for the 'bp' unit string
BS = "31-Dec-25"
FY = "FY25"
BS_H1 = "30-Jun-26"  # interim balance sheet for the H1-26 re-anchor sensitivity
H1 = "H1-26"
MATURITY_YEARS = ["2026", "2027", "2028", "2029", "2030", "2031+"]
MULTIPLIERS = ["flat", "minus10", "minus20"]
THRESHOLDS = ["low", "high"]


def load_inputs(a=None):
    """Every input the credit core uses. PLACEHOLDER rows are not read."""
    a = a or Assumptions()
    return {
        "ebitda": a.sar_m("group_ebitda", FY),
        "borrowings": a.num("total_borrowings", BS),
        "leases": a.num("lease_liabilities", BS),
        "cash": a.num("cash_and_equivalents", BS),
        "time_deposits": a.num("time_deposits", BS),
        "undrawn": a.num("undrawn_facilities", BS),
        "interest_borrowings": a.num("interest_expense_borrowings", FY),
        "finance_cost": a.num("finance_cost", FY),
        "principal": a.num("debt_principal_total", BS),
        "sukuk": a.num("sukuk_fixed_principal", BS),
        "fixed_borrowings": a.num("fixed_rate_borrowings", BS),
        "maturities": {y: a.num("debt_maturity_principal", y) for y in MATURITY_YEARS},
        "r": a.num("effective_interest_rate", FY),
        "tau": a.num("tau_eff", FY),
        "da": a.num("da_total", FY),
        "nci": a.num("dividends_to_nci_fy25", FY),
        "capex_guidance": a.num("capex_guidance_2026", "FY26"),
        "shock_bp": a.num("credit_rate_shock_bp"),
        "years": list(range(int(a.num("credit_first_year")), int(a.num("credit_last_year")) + 1)),
        "multipliers": {k: a.num("credit_ebitda_multiplier", k) for k in MULTIPLIERS},
        "thresholds": {k: a.num("credit_threshold", k) for k in THRESHOLDS},
        "search": (a.num("credit_capex_search_low"), a.num("credit_capex_search_high"),
                   a.num("credit_capex_search_tol")),
    }


def year_fractions(a=None):
    """Step lengths in years for the H1-26 re-anchor: the first model year runs from 30-Jun-26, so its share is the
    months left after H1; later years are whole."""
    a = a or Assumptions()
    from src.inputs import period_months
    mpy = a.num("months_per_year")
    n = int(a.num("credit_last_year")) - int(a.num("credit_first_year")) + 1
    return [1 - len(period_months(H1)) / mpy] + [1.0] * (n - 1)


CAPEX_LINES = ["capex_mine_properties", "capex_ppe", "capex_cwip", "capex_intangibles"]


def named_capex_cases(a=None):
    """Flat annual capex cases reported beside the grid (named_capex_cases row): {name: {capex, basis}}."""
    a = a or Assumptions()
    from src.inputs import period_months
    h1 = sum(a.num(k, H1) for k in CAPEX_LINES)
    annualize = a.num("months_per_year") / len(period_months(H1))
    values = {"zero": (0.0, "no capex"),
              "fy25_actual": (a.num("capex_total_fy25", FY), "FY25 additions, cash flow statement (IR p.131)"),
              "h1_26_runrate": (h1 * annualize, f"H1-26 additions {h1:,.2f} x {annualize:g} (interim p.11)"),
              "guidance": (a.num("capex_guidance_2026", "FY26"), "2026 guidance marker used in the base"),
              "guidance_q1_usd": (a.sar_m("capex_guidance_2026_usd", "FY26"), "Q1-26 release: approximately USD 4.2bn at the peg")}
    return {k: {"capex": values[k][0], "basis": values[k][1]} for k in a.list("named_capex_cases")}


def h1_reanchor_inputs(inp, a=None):
    """Sensitivity: start from the 30-Jun-26 interim balance sheet and LTM-to-Q2-26 EBITDA instead of 31-Dec-25 / FY25.
    The first step is H2-26 (flows scaled by its year fraction); leverage tests stay at each 31 December. Rates, tax,
    D&A, NCI and undrawn facilities are unchanged FY25 / 31-Dec-25 values (decisions 62)."""
    a = a or Assumptions()
    borrowings = a.num("borrowings_noncurrent", BS_H1) + a.num("borrowings_current", BS_H1)
    ltm = sum(a.sar_m("group_ebitda", q) for q in a.list("ltm_hist_quarters"))
    return {**inp, "borrowings": borrowings, "cash": a.num("cash_and_equivalents", BS_H1),
            "time_deposits": a.num("time_deposits", BS_H1), "ebitda": ltm, "year_frac": year_fractions(a)}


def severance_fixed_inputs(inp, a=None):
    """Sensitivity: the mining severance fee as a fixed annual charge at its FY25 level, with tau on income
    recomputed without it. Base keeps severance inside tau_eff (income-based); see docs/decisions.md."""
    a = a or Assumptions()
    tau_ex = (a.num("zakat_expense", FY) - a.num("income_tax_credit", FY)) / a.num("profit_before_zakat_tax_severance", FY)
    return {**inp, "tau": tau_ex, "tax_fixed": a.num("severance_fees", FY)}


def debt_currency(a=None):
    """Note 35.11 drawdown balances (USD m) by currency, and the floating split given the fixed instruments."""
    a = a or Assumptions()
    rows = a.df[(a.df.key == "debt_ccy_usd_m") & (a.df.period != "total")]
    fixed = set(a.list("debt_ccy_fixed"))
    out = []
    for _, r in rows.iterrows():
        out.append({"instrument": r.period, "usd_m": float(r.value), "currency": a.str("debt_ccy_currency", r.period),
                    "fixed": r.period in fixed})
    tot = sum(r["usd_m"] for r in out)
    usd = sum(r["usd_m"] for r in out if r["currency"] == "USD")
    flt = [r for r in out if not r["fixed"]]
    flt_tot = sum(r["usd_m"] for r in flt)
    flt_usd = sum(r["usd_m"] for r in flt if r["currency"] == "USD")
    return {"instruments": out, "sum_usd_m": tot, "stated_total_usd_m": a.num("debt_ccy_usd_m", "total"),
            "usd_share_total": usd / tot, "sar_share_total": 1 - usd / tot,
            "floating_sum_usd_m": flt_tot, "usd_share_floating": flt_usd / flt_tot, "sar_share_floating": 1 - flt_usd / flt_tot,
            "fixed_share_note_35_11": 1 - flt_tot / tot}


def rate_sensitivity_vs_filing(inp, a=None):
    """Model +100bp annual cost vs the company's Note 46.1.2 figure, for FY25 and the FY24 comparative, with the
    implied rate on candidate bases. The note gives no basis; this shows which bases it is not."""
    a = a or Assumptions()
    bump = inp["shock_bp"] / BP_PER_UNIT
    out = {}
    for per in ("31-Dec-25", "31-Dec-24"):
        fixed, var = a.num("fixed_rate_borrowings", per), a.num("variable_rate_borrowings", per)
        filing = a.num("rate_sens_100bp_filing", per)
        out[per] = {"filing": filing, "model_variable_year_end": var * bump, "all_principal_year_end": (fixed + var) * bump,
                    "filing_over_variable": filing / var, "filing_over_principal": filing / (fixed + var),
                    "gap_vs_model": filing - var * bump}
    return out


def floating_share(inp):
    """Share of principal at a variable rate: 1 - fixed-rate borrowings (sukuk and SIDF, Note 46.1.2) / principal."""
    return 1 - inp["fixed_borrowings"] / inp["principal"]


def metrics(inp):
    """FY25 credit metrics. ND excludes leases (company definition)."""
    e = inp["ebitda"]
    liquid = inp["cash"] + inp["time_deposits"]
    nd = inp["borrowings"] - liquid
    nd_leases = nd + inp["leases"]
    floating = floating_share(inp)
    return {
        "net_debt": nd,
        "net_debt_incl_leases": nd_leases,
        "leverage": nd / e,
        "leverage_incl_leases": nd_leases / e,
        "ebitda_cushion": {k: 1 - nd / (x * e) for k, x in inp["thresholds"].items()},
        "interest_cover_borrowings": e / inp["interest_borrowings"],
        "interest_cover_finance_cost": e / inp["finance_cost"],
        "liquidity": liquid + inp["undrawn"],
        "floating_share": floating,
        "rate_shock_cost": floating * inp["principal"] * inp["shock_bp"] / BP_PER_UNIT,
    }


def maturity_table(inp):
    return [{"year": y, "principal": v, "share": v / inp["principal"]} for y, v in inp["maturities"].items()]


def shocked_rate(inp, shock="none"):
    """All-in rate. 'floating': shock on the floating share only (blended rate). 'all': shock on all debt."""
    bump = inp["shock_bp"] / BP_PER_UNIT
    return inp["r"] + {"none": 0.0, "floating": floating_share(inp) * bump, "all": bump}[shock]


def waterfall(ebitda, capex, inp, rate=None):
    """Debt roll-forward. ebitda: scalar or array whose last axis is years. Maturities are refinanced: gross debt
    moves with free cash flow only. Cash and time deposits stay constant. L is +inf when EBITDA <= 0.
    inp['year_frac'] (optional, H1-26 re-anchor): flows in step t are scaled by its length in years; EBITDA stays an
    annual rate, so leverage is net debt over annual EBITDA. Absent, every step is a full year (base)."""
    r = inp["r"] if rate is None else rate
    n = len(inp["years"])
    E = np.broadcast_to(np.asarray(ebitda, dtype=float), np.shape(ebitda)[:-1] + (n,)
                        if np.ndim(ebitda) else (n,))
    liquid = inp["cash"] + inp["time_deposits"]
    frac = inp.get("year_frac")
    D = np.empty(E.shape[:-1] + (n + 1,))
    D[..., 0] = inp["borrowings"]
    interest, tax, fcf = np.empty(E.shape), np.empty(E.shape), np.empty(E.shape)
    for t in range(n):
        if frac is None:
            interest[..., t] = r * D[..., t]
            tax[..., t] = inp["tau"] * np.maximum(E[..., t] - inp["da"] - interest[..., t], 0) + inp.get("tax_fixed", 0.0)
            fcf[..., t] = E[..., t] - interest[..., t] - tax[..., t] - capex - inp["nci"]
        else:
            f = frac[t]
            interest[..., t] = r * D[..., t] * f
            tax[..., t] = inp["tau"] * np.maximum((E[..., t] - inp["da"]) * f - interest[..., t], 0) + inp.get("tax_fixed", 0.0) * f
            fcf[..., t] = (E[..., t] - capex - inp["nci"]) * f - interest[..., t] - tax[..., t]
        D[..., t + 1] = D[..., t] - fcf[..., t]
    return {"E": E, "D": D, "interest": interest, "tax": tax, "fcf": fcf, "L": leverage(D[..., 1:] - liquid, E)}


def funding_gap(D, inp):
    """Cumulative deficit since 31-Dec-25 against the fixed funding stock (cash + time deposits + undrawn).
    Maturities are refinanced, so the deficit is the rise in gross debt. Flag only: the debt path is unchanged."""
    cum = D[..., 1:] - D[..., [0]]
    cap = metrics(inp)["liquidity"]
    return {"cumulative_deficit": cum, "cap": cap, "by_year": cum > cap, "gap": (cum > cap).any(axis=-1)}


def funding_gap_breakeven(inp, multiplier):
    """Capex at which the cumulative deficit first exceeds the funding stock, flat EBITDA at multiplier."""
    E = multiplier * inp["ebitda"]
    capex = bisect_capex(lambda c: bool(funding_gap(waterfall(E, c, inp)["D"], inp)["gap"]), inp["search"])
    w = waterfall(E, capex, inp)
    return {"capex": capex, "first_gap_year": inp["years"][int(np.argmax(funding_gap(w["D"], inp)["by_year"]))],
            "leverage_2030": float(w["L"][-1])}


def funding_gap_table(inp):
    return [{"scenario": k, "multiplier": m, **funding_gap_breakeven(inp, m)} for k, m in inp["multipliers"].items()]


def bisect_capex(crossed, search):
    """Smallest capex (within tol) where crossed(capex) is true; assumes crossed is monotone in capex."""
    lo, hi, tol = search
    if crossed(lo) or not crossed(hi):
        raise ValueError(f"no crossing inside capex search range {search}")
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if crossed(mid) else (mid, hi)
    return hi


def breakeven(inp, multiplier, x, rate=None):
    """Capex at which L_2030 first exceeds x, with the first year L > x at that capex."""
    E = multiplier * inp["ebitda"]
    capex = bisect_capex(lambda c: waterfall(E, c, inp, rate)["L"][-1] > x, inp["search"])
    L = waterfall(E, capex, inp, rate)["L"]
    return {"capex": capex, "first_breach_year": inp["years"][int(np.argmax(L > x))], "L_path": L.tolist()}


def breakeven_table(inp):
    rows = []
    for mk, m in inp["multipliers"].items():
        for tk, x in inp["thresholds"].items():
            base = breakeven(inp, m, x)
            shocked = breakeven(inp, m, x, shocked_rate(inp, "floating"))
            all_debt = breakeven(inp, m, x, shocked_rate(inp, "all"))
            rows.append({"scenario": mk, "multiplier": m, "threshold": x, "breakeven_capex": base["capex"],
                         "first_breach_year": base["first_breach_year"],
                         "breakeven_capex_shock_floating": shocked["capex"],
                         "first_breach_year_shock_floating": shocked["first_breach_year"],
                         "breakeven_capex_shock_all_debt": all_debt["capex"]})
    return rows
