"""Excel export of the credit core. Metrics, Waterfall and Maturities are live formulas on the Inputs sheet."""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from src.credit import BP_PER_UNIT, BS, FY, MATURITY_YEARS, MULTIPLIERS, THRESHOLDS
from src.inputs import Assumptions

FONT = "Arial"
BLACK, BLUE, GREEN = "000000", "0000FF", "008000"
YELLOW = PatternFill("solid", fgColor="FFFF00")
HEAD_FILL = PatternFill("solid", fgColor="E7E6E6")
NUM, TIMES, PCT = "#,##0.00;(#,##0.00);-", '0.000"x"', "0.0%"

INPUT_ROWS = [("group_ebitda", FY), ("total_borrowings", BS), ("lease_liabilities", BS),
              ("cash_and_equivalents", BS), ("time_deposits", BS), ("undrawn_facilities", BS),
              ("interest_expense_borrowings", FY), ("finance_cost", FY), ("debt_principal_total", BS),
              ("sukuk_fixed_principal", BS), ("fixed_rate_borrowings", BS), ("effective_interest_rate", FY), ("tau_eff", FY), ("da_total", FY),
              ("dividends_to_nci_fy25", FY), ("capex_guidance_2026", "FY26"), ("credit_rate_shock_bp", "")]
INPUT_ROWS += [("debt_maturity_principal", y) for y in MATURITY_YEARS]
INPUT_ROWS += [("credit_ebitda_multiplier", k) for k in MULTIPLIERS]
INPUT_ROWS += [("credit_threshold", k) for k in THRESHOLDS]

CAPEX_CELL = "B3"
CAPEX_LABEL = "User input: 2026 guidance shown, held flat is an assumption"
WF_ROWS = ["EBITDA", "Interest", "Tax", "Capex", "NCI dividends", "FCF", "Gross debt", "Net debt", "Leverage (x)"]


def _cell(ws, ref, value, color=BLACK, bold=False, fmt=None, fill=None):
    c = ws[ref]
    c.value = value
    c.font = Font(name=FONT, size=10, color=color, bold=bold)
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    return c


def _header(ws, row, labels):
    for j, label in enumerate(labels, 1):
        _cell(ws, f"{get_column_letter(j)}{row}", label, bold=True, fill=HEAD_FILL)


def _widths(ws, widths):
    for j, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(j)].width = w


def _inputs_sheet(wb, a):
    ws = wb.active
    ws.title = "Inputs"
    _cell(ws, "A1", "Inputs from inputs/assumptions.csv. Blue = sourced input or ANALYST setting. SAR m unless stated.",
          bold=True)
    _header(ws, 2, ["key", "value", "unit", "period", "source", "page"])
    refs = {}
    for i, (key, period) in enumerate(INPUT_ROWS, 3):
        r = a.row(key, period)
        assert "PLACEHOLDER" not in r.source, key
        _cell(ws, f"A{i}", key)
        _cell(ws, f"B{i}", float(r.value), color=BLUE, fmt="#,##0.00##")
        _cell(ws, f"C{i}", r.unit)
        _cell(ws, f"D{i}", period)
        _cell(ws, f"E{i}", r.source)
        _cell(ws, f"F{i}", r.page)
        refs[(key, period)] = f"Inputs!$B${i}"
    _widths(ws, [32, 13, 8, 11, 62, 34])
    return refs


def _metrics_sheet(wb, x):
    ws = wb.create_sheet("Metrics")
    _cell(ws, "A1", "FY25 credit metrics (SAR m). Live formulas on Inputs.", bold=True)
    _header(ws, 2, ["metric", "value", "unit", "definition"])
    e, debt = x[("group_ebitda", FY)], x[("total_borrowings", BS)]
    cash, td = x[("cash_and_equivalents", BS)], x[("time_deposits", BS)]
    low, high = x[("credit_threshold", "low")], x[("credit_threshold", "high")]
    principal = x[("debt_principal_total", BS)]
    rows = [
        ("net_debt", f"={debt}-{cash}-{td}", "SAR m", NUM,
         "Borrowings - cash - time deposits; leases excluded (company definition)"),
        ("net_debt_incl_leases", f"=B3+{x[('lease_liabilities', BS)]}", "SAR m", NUM, "Net debt + lease liabilities"),
        ("leverage", f"=B3/{e}", "x", TIMES, "Net debt / FY25 group EBITDA"),
        ("leverage_incl_leases", f"=B4/{e}", "x", TIMES, "Net debt incl. leases / FY25 group EBITDA"),
        ("ebitda_cushion_low", f"=1-B3/({low}*{e})", "ratio", PCT,
         "EBITDA fall that takes leverage to the low threshold"),
        ("ebitda_cushion_high", f"=1-B3/({high}*{e})", "ratio", PCT,
         "EBITDA fall that takes leverage to the high threshold"),
        ("interest_cover_borrowings", f"={e}/{x[('interest_expense_borrowings', FY)]}", "x", TIMES,
         "EBITDA / interest on borrowings"),
        ("interest_cover_finance_cost", f"={e}/{x[('finance_cost', FY)]}", "x", TIMES, "EBITDA / total finance cost"),
        ("liquidity", f"={cash}+{td}+{x[('undrawn_facilities', BS)]}", "SAR m", NUM,
         "Cash + time deposits + undrawn facilities"),
        ("floating_share", f"=1-{x[('fixed_rate_borrowings', BS)]}/{principal}", "ratio", PCT,
         "1 - fixed-rate borrowings (sukuk + SIDF, Note 46.1.2) / total principal"),
        ("rate_shock_cost", f"=B12*{principal}*{x[('credit_rate_shock_bp', '')]}/{BP_PER_UNIT:.0f}", "SAR m", NUM,
         "Floating share x principal x rate shock"),
    ]
    for i, (name, formula, unit, fmt, note) in enumerate(rows, 3):
        _cell(ws, f"A{i}", name)
        _cell(ws, f"B{i}", formula, fmt=fmt)
        _cell(ws, f"C{i}", unit)
        _cell(ws, f"D{i}", note)
    _widths(ws, [30, 14, 8, 70])


def _waterfall_sheet(wb, x, inp):
    ws = wb.create_sheet("Waterfall")
    _cell(ws, "A1", "Annual waterfall from 31-Dec-25 (SAR m). Change only the yellow cell.", bold=True)
    _cell(ws, "A3", "Annual capex (SAR m)", bold=True)
    _cell(ws, CAPEX_CELL, inp["capex_guidance"], color=BLUE, fmt="#,##0.00", fill=YELLOW)
    _cell(ws, "C3", CAPEX_LABEL)
    _cell(ws, "A4", "EBITDA multiplier")
    _cell(ws, "B4", f"={x[('credit_ebitda_multiplier', 'flat')]}", color=GREEN, fmt="0.00")
    _cell(ws, "C4", "Flat scenario. Maturities refinanced; cash and time deposits constant; no EBITDA from new capacity.")
    _header(ws, 6, ["SAR m", "31-Dec-25"] + [str(y) for y in inp["years"]])
    row = {name: 7 + i for i, name in enumerate(WF_ROWS)}
    for name, i in row.items():
        _cell(ws, f"A{i}", name)
    liquid = f"{x[('cash_and_equivalents', BS)]}-{x[('time_deposits', BS)]}"
    _cell(ws, f"B{row['Gross debt']}", f"={x[('total_borrowings', BS)]}", color=GREEN, fmt=NUM)
    _cell(ws, f"B{row['Net debt']}", f"=B{row['Gross debt']}-{liquid}", fmt=NUM)
    for j in range(3, 3 + len(inp["years"])):
        c, p = get_column_letter(j), get_column_letter(j - 1)
        ref = {k: f"{c}{v}" for k, v in row.items()}
        _cell(ws, ref["EBITDA"], f"=$B$4*{x[('group_ebitda', FY)]}", fmt=NUM)
        _cell(ws, ref["Interest"], f"={x[('effective_interest_rate', FY)]}*{p}{row['Gross debt']}", fmt=NUM)
        _cell(ws, ref["Tax"], f"={x[('tau_eff', FY)]}*MAX({ref['EBITDA']}-{x[('da_total', FY)]}-{ref['Interest']},0)",
              fmt=NUM)
        _cell(ws, ref["Capex"], f"=${CAPEX_CELL[0]}${CAPEX_CELL[1:]}", fmt=NUM)
        _cell(ws, ref["NCI dividends"], f"={x[('dividends_to_nci_fy25', FY)]}", color=GREEN, fmt=NUM)
        _cell(ws, ref["FCF"], f"={ref['EBITDA']}-{ref['Interest']}-{ref['Tax']}-{ref['Capex']}-{ref['NCI dividends']}",
              fmt=NUM)
        _cell(ws, ref["Gross debt"], f"={p}{row['Gross debt']}-{ref['FCF']}", fmt=NUM)
        _cell(ws, ref["Net debt"], f"={ref['Gross debt']}-{liquid}", fmt=NUM)
        _cell(ws, ref["Leverage (x)"], f'=IF({ref["EBITDA"]}>0,{ref["Net debt"]}/{ref["EBITDA"]},"EBITDA<=0")',
              fmt=TIMES)
    _widths(ws, [24, 14] + [13] * len(inp["years"]))


def _breakeven_sheet(wb, table):
    ws = wb.create_sheet("Breakeven")
    _cell(ws, "A1", "Values from Python (src/credit.py bisection), not live formulas. SAR m per year.", bold=True)
    cols = [("Scenario", "scenario"), ("EBITDA multiplier", "multiplier"), ("Threshold (x)", "threshold"),
            ("Breakeven capex", "breakeven_capex"), ("First breach year", "first_breach_year"),
            ("Breakeven, +shock on floating share", "breakeven_capex_shock_floating"),
            ("Breakeven, +shock on all debt", "breakeven_capex_shock_all_debt")]
    _header(ws, 2, [c[0] for c in cols])
    for i, r in enumerate(table, 3):
        for j, (_, k) in enumerate(cols, 1):
            fmt = "#,##0" if "capex" in k else ("0.0" if k in ("multiplier", "threshold") else None)
            _cell(ws, f"{get_column_letter(j)}{i}", r[k], fmt=fmt)
    _widths(ws, [12, 17, 14, 16, 17, 34, 29])


def _maturities_sheet(wb, x):
    ws = wb.create_sheet("Maturities")
    _cell(ws, "A1", "Principal maturity profile at 31-Dec-25 (SAR m). Audited FS Note 35.10.", bold=True)
    _header(ws, 2, ["Year", "Principal", "Share of principal"])
    last = 2 + len(MATURITY_YEARS)
    for i, y in enumerate(MATURITY_YEARS, 3):
        _cell(ws, f"A{i}", y)
        _cell(ws, f"B{i}", f"={x[('debt_maturity_principal', y)]}", color=GREEN, fmt=NUM)
        _cell(ws, f"C{i}", f"=B{i}/{x[('debt_principal_total', BS)]}", fmt=PCT)
    _cell(ws, f"A{last + 1}", "Total", bold=True)
    _cell(ws, f"B{last + 1}", f"=SUM(B3:B{last})", bold=True, fmt=NUM)
    _cell(ws, f"C{last + 1}", f"=B{last + 1}/{x[('debt_principal_total', BS)]}", bold=True, fmt=PCT)
    _widths(ws, [10, 14, 18])


def _funding_sheet(wb, inp, funding, mc_rows):
    ws = wb.create_sheet("Funding gap")
    _cell(ws, "A1", "Cumulative deficit against the funding stock. Live on the Waterfall sheet's yellow capex cell (SAR m).",
          bold=True)
    _header(ws, 3, ["SAR m"] + [str(y) for y in inp["years"]])
    _cell(ws, "A4", "Cumulative deficit")
    _cell(ws, "A5", "Funding stock (cash + TD + undrawn)")
    _cell(ws, "A6", "Headroom")
    _cell(ws, "A7", "Flag")
    debt_row = 7 + WF_ROWS.index("Gross debt")
    for j in range(2, 2 + len(inp["years"])):
        c, wf = get_column_letter(j), get_column_letter(j + 1)
        _cell(ws, f"{c}4", f"=Waterfall!{wf}{debt_row}-Waterfall!$B${debt_row}", color=GREEN, fmt=NUM)
        _cell(ws, f"{c}5", "=Metrics!$B$11", color=GREEN, fmt=NUM)
        _cell(ws, f"{c}6", f"={c}5-{c}4", fmt=NUM)
        _cell(ws, f"{c}7", f'=IF({c}4>{c}5,"GAP","OK")')
    _cell(ws, "A9", "Funding-gap breakeven: values from Python (src/credit.py bisection), not live. SAR m per year.", bold=True)
    _header(ws, 10, ["Scenario", "EBITDA multiplier", "Breakeven capex", "First gap year", "Leverage 2030 (x)"])
    for i, r in enumerate(funding, 11):
        _cell(ws, f"A{i}", r["scenario"])
        _cell(ws, f"B{i}", r["multiplier"], fmt="0.0")
        _cell(ws, f"C{i}", r["capex"], fmt="#,##0")
        _cell(ws, f"D{i}", r["first_gap_year"])
        _cell(ws, f"E{i}", r["leverage_2030"], fmt=TIMES)
    start = 12 + len(funding)
    _cell(ws, f"A{start}", "P(funding gap by 2030): values from Python (src/credit_mc.py), not live. 95% CI on antithetic pair means.",
          bold=True)
    _header(ws, start + 1, ["Capex (SAR m)", "P", "CI low", "CI high"])
    for i, r in enumerate(mc_rows, start + 2):
        g = r["funding_gap"]
        _cell(ws, f"A{i}", r["capex"], fmt="#,##0")
        for col, k in zip("BCD", ("p", "lo", "hi")):
            _cell(ws, f"{col}{i}", g[k], fmt=PCT)
    _widths(ws, [34, 17, 15, 14, 16, 14])


VALUES_NOTE = "Values from Python (results/overnight/*.json), not live formulas. Capex is a constant annual amount over 2026-2030 on a grid, not a forecast."
INFEASIBLE = "infeasible"


def _table(ws, start, title, labels, rows, fmts, widths=None):
    """Writes a labeled block of values. Returns the next free row."""
    _cell(ws, f"A{start}", title, bold=True)
    _header(ws, start + 1, labels)
    for i, r in enumerate(rows, start + 2):
        for j, (v, f) in enumerate(zip(r, fmts), 1):
            _cell(ws, f"{get_column_letter(j)}{i}", INFEASIBLE if v is None else v, fmt=None if v is None else f)
    return start + 3 + len(rows)


def _policies_sheet(wb, items):
    ws = wb.create_sheet("Policies")
    _cell(ws, "A1", VALUES_NOTE, bold=True)
    _cell(ws, "A2", "Breach = P(max L > 3.0x over 2026-2030). Differences are paired against no policy on common draws, 95% CI.")
    q7 = items["q7_collar"]["gbm"]["rows"]
    caps = sorted({r["capex"] for r in items["q9_deferral"]["rows"]})
    rows = [[r["capex"], r["ratio"], r["p"], r["diff"], r["lo"], r["hi"]] for r in q7 if r["ratio"] > 0 and r["capex"] in caps]
    nxt = _table(ws, 4, "Q7 aluminium zero-cost collar (Black-76), GBM prices", ["Capex (SAR m)", "Hedge ratio", "P breach", "Change", "CI low", "CI high"],
                 rows, ["#,##0", PCT, PCT, PCT, PCT, PCT])
    roic = Assumptions().num("on_opt_roic")
    q9 = [r for r in items["q9_deferral"]["rows"] if r["roic"] == roic]
    rows = [[r["capex"], r["trigger"], r["defer"], r["p"], r["diff"], r["lo"], r["hi"], r["ebitda_forgone_per_year"]["mean"], r["mean_backlog_2030"]] for r in q9]
    nxt = _table(ws, nxt, f"Q9 capex deferral, ROIC on deferred capex {roic:.0%} (analyst grid, not a forecast)",
                 ["Capex (SAR m)", "Trigger (x)", "Deferred share", "P breach", "Change", "CI low", "CI high", "EBITDA forgone (SAR m/yr)", "Backlog 2030 (SAR m)"],
                 rows, ["#,##0", '0.00"x"', PCT, PCT, PCT, PCT, PCT, NUM, "#,##0"])
    q11 = items["q11_rates"]
    rows = [[r["capex"], r["swap_share"], r["p"], r["vs_constant"]["diff"], r["vs_unswapped"]["diff"], r["vs_unswapped"]["lo"], r["vs_unswapped"]["hi"],
             r["extra_interest_per_year"]["mean"]] for r in q11["rows"]]
    _table(ws, nxt, f"Q11 Vasicek floating rate (SOFR proxy for SAIBOR) and pay-fixed swap at {q11['swap_rate_5y']:.2%}",
           ["Capex (SAR m)", "Swap share", "P breach", "vs constant rate", "vs unswapped", "CI low", "CI high", "Extra interest (SAR m/yr)"],
           rows, ["#,##0", PCT, PCT, PCT, PCT, PCT, PCT, NUM])
    _widths(ws, [16, 13, 15, 14, 14, 12, 12, 24, 20])


def _frontier_sheet(wb, items):
    ws = wb.create_sheet("Frontier")
    q12 = items["q12_optimize"]
    _cell(ws, "A1", VALUES_NOTE, bold=True)
    _cell(ws, "A2", f"Rule: {q12['rule']}. 'infeasible' = UCB above the limit even at zero capex. {q12['n_paths']:,} paths; ROIC {q12['roic']:.0%}.")
    lims = q12["limits_shown"]
    labels = ["Config"] + [f"s* GBM, p_max {l:.0%}" for l in lims] + [f"s* OU, p_max {l:.0%}" for l in lims] + ["Fresh-stream p at s*", "Fresh UCB", "s* at 2n"]
    rows = []
    for r in q12["frontier"]:
        v = r["validation"]
        rows.append([r["config"]] + [r[f"gbm_{l}"] for l in lims] + [r[f"ou_{l}"] for l in lims] +
                    ([v["fresh_stream"]["p"], v["fresh_stream"]["hi"], v["s_star_at_2n"]] if v else ["n/a (no s*)"] * 3))
    nxt = _table(ws, 4, "Q12 capex frontier by policy config (SAR m per year, flat)", labels, rows,
                 [None] + ["#,##0"] * (2 * len(lims)) + [PCT, PCT, "#,##0"])
    rows = [[f"seed {e['seed']}", e["n"], e["constant_rate"]["p"], e["constant_rate"]["lo"], e["constant_rate"]["hi"], e["vasicek"]["p"], e["vasicek"]["lo"], e["vasicek"]["hi"]]
            for e in q12["zero_capex_no_policy_large_sample"]]
    nxt = _table(ws, nxt, "No policy, zero capex, large samples",
                 ["Run", "Paths", "P constant rate", "CI low", "CI high", "P Vasicek", "CI low", "CI high"], rows, [None, "#,##0", PCT, PCT, PCT, PCT, PCT, PCT])
    rows = [[k.replace("_", " "), v["p"], v["lo"], v["hi"]] for k, v in q12["zero_capex_breach_by_volatility_source"].items()]
    _table(ws, nxt, "Zero-capex breach by volatility source (model-risk caveat)", ["Case", "P breach", "CI low", "CI high"], rows, [None, PCT, PCT, PCT])
    _widths(ws, [46] + [17] * (2 * len(lims)) + [18, 12, 12])


def _passthrough_sheet(wb, pt, items):
    """Pass-through axis: zero-capex breach and frontiers at each reported beta (values, not formulas)."""
    ws = wb.create_sheet("Pass-through")
    _cell(ws, "A1", "Values from Python (results/credit.json passthrough, overnight q12), not live formulas.", bold=True)
    _cell(ws, "A2", "Pass-through = share of a price move that reaches segment EBITDA; 1.00 = costs fixed (stress). Same draws at every value.")
    lims = pt["limits"]
    rows = []
    for b, blk in pt["by_beta"].items():
        z = blk["zero_capex"]
        rows.append([float(b), z["high"]["p"], z["high"]["lo"], z["high"]["hi"], z["low"]["p"], z["low"]["hi"]]
                    + [blk["frontier"]["high"][str(lim)]["s_star_ucb"] if blk["frontier"]["high"][str(lim)]["s_star_ucb"] is not None else "infeasible" for lim in lims])
    nxt = _table(ws, 4, f"Tier 2 ({pt['n_paths']:,} paths): zero-capex breach and capex frontier on the grid",
                 ["Pass-through", f"P breach {pt['threshold_high']:g}x", "CI low", "CI high", "P breach 2.5x", "CI high"] + [f"s* at {lim:.0%} (SAR m)" for lim in lims],
                 rows, ['0.00', PCT, PCT, PCT, PCT, PCT] + ["#,##0"] * len(lims))
    rows = []
    for b in pt["by_beta"]:
        q = items.get("q12_optimize" if float(b) == 1.0 else f"q12_optimize__beta{b}")
        if q is None:
            continue
        for r in q["frontier"]:
            if r["trigger"] is None and r["swap"] == 0:
                rows.append([float(b), r["config"]] + [r[f"gbm_{lim}"] if r[f"gbm_{lim}"] is not None else "infeasible" for lim in lims])
    _table(ws, nxt, "Q12 frontier (Vasicek rates, bisection), hedge only",
           ["Pass-through", "Policy"] + [f"s* at {lim:.0%} (SAR m)" for lim in lims], rows, ['0.00', None] + ["#,##0"] * len(lims))
    _widths(ws, [14, 34, 14, 12, 14, 12, 18, 18])


def build(path, inp, table, funding, mc_rows, overnight=None, passthrough=None):
    """overnight: results/overnight items. When given, the Policies and Frontier sheets are added after the formula sheets."""
    wb = Workbook()
    x = _inputs_sheet(wb, Assumptions())
    _metrics_sheet(wb, x)
    _waterfall_sheet(wb, x, inp)
    _breakeven_sheet(wb, table)
    _maturities_sheet(wb, x)
    _funding_sheet(wb, inp, funding, mc_rows)
    if overnight:
        _policies_sheet(wb, overnight)
        _frontier_sheet(wb, overnight)
    if passthrough:
        _passthrough_sheet(wb, passthrough, overnight or {})
    wb.calculation.fullCalcOnLoad = True
    _save_deterministic(wb, path, Assumptions().str("price_anchor_date"))


def _save_deterministic(wb, path, stamp):
    """Save with fixed document and zip-entry timestamps so reruns give identical bytes.
    openpyxl's wb.save() stamps 'modified' with the wall clock, and zipfile stamps each entry."""
    import datetime
    import io
    import zipfile
    from openpyxl.writer.excel import ExcelWriter
    t = datetime.datetime.fromisoformat(stamp)
    wb.properties.created = wb.properties.modified = t
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        ExcelWriter(wb, z).write_data()
    with zipfile.ZipFile(buf) as src, zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            dst.writestr(zipfile.ZipInfo(info.filename, date_time=t.timetuple()[:6]), src.read(info.filename),
                         compress_type=zipfile.ZIP_DEFLATED)
