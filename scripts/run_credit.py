"""Credit core results: results/credit.json, results/tables/*.csv, Excel model, figures. Never fetches data."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src import credit, credit_analysis, credit_mc, credit_passthrough, credit_xlsx, disruption, joint_ci, passthrough, plots  # noqa: E402
from src.inputs import Assumptions  # noqa: E402
from src.report_utils import clean, git_hash, load_items, out_root, set_out_dir_from_argv, zero_hit_bounds  # noqa: E402

set_out_dir_from_argv(sys.argv)
RES = out_root()


def write_csv(rows, name):
    (RES / "tables").mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(RES / "tables" / name, index=False, lineterminator="\n")


def waterfall_table(inp, capex):
    w = credit.waterfall(inp["ebitda"], capex, inp)
    return [{"year": y, "ebitda": w["E"][t], "interest": w["interest"][t], "tax": w["tax"][t], "capex": capex,
             "nci_dividends": inp["nci"], "fcf": w["fcf"][t], "debt": w["D"][t + 1], "leverage": w["L"][t]}
            for t, y in enumerate(inp["years"])]


def build():
    inp = credit.load_inputs()
    a = Assumptions()
    table = credit.breakeven_table(inp)
    out = {
        "git_hash": git_hash(),
        "base": {"balance_sheet": credit.BS, "ebitda_period": credit.FY, "ebitda": inp["ebitda"],
                 "r": inp["r"], "r_shock_floating": credit.shocked_rate(inp, "floating"),
                 "r_shock_all": credit.shocked_rate(inp, "all"), "tau": inp["tau"], "da": inp["da"],
                 "nci": inp["nci"], "capex_guidance_2026": inp["capex_guidance"],
                 "borrowings": inp["borrowings"], "cash": inp["cash"], "time_deposits": inp["time_deposits"],
                 "leases": inp["leases"], "undrawn": inp["undrawn"], "sukuk": inp["sukuk"],
                 "principal": inp["principal"], "interest_borrowings": inp["interest_borrowings"],
                 "finance_cost": inp["finance_cost"], "target_low": a.num("target_nd_ebitda_low", "policy"),
                 "target_high": a.num("target_nd_ebitda_high", "policy"),
                 "thresholds": inp["thresholds"], "multipliers": inp["multipliers"],
                 "shock_bp": inp["shock_bp"]},
        "metrics": credit.metrics(inp),
        "maturities": credit.maturity_table(inp),
        "breakeven": table,
        "waterfall_at_guidance": waterfall_table(inp, inp["capex_guidance"]),
        "funding_gap": {"cap": credit.metrics(inp)["liquidity"], "breakeven": credit.funding_gap_table(inp)},
        "stochastic": credit_mc.results(inp, table),
        "output_analysis": credit_analysis.results(inp, a),
        "input_diagnostics": credit_analysis.input_diagnostics(a)[0],
        "regression_sensitivity": credit_analysis.regression_sensitivity(inp, credit_mc.load_model(a)),
        "regression_sensitivity_by_beta": {credit_passthrough.key(b): credit_analysis.regression_sensitivity(inp, credit_mc.load_model(a, beta=b))
                                           for b in credit_mc.passthrough_values(a, "credit_passthrough_report")},
        "passthrough_regression": passthrough.results(a),
        "passthrough": credit_passthrough.results(inp, table, a),
        "debt_currency": credit.debt_currency(a),
        "rate_sensitivity_vs_filing": credit.rate_sensitivity_vs_filing(inp, a),
        "overnight": zero_hit_bounds(load_items(), a.num("zero_hit_bound_k")),
    }
    out["joint_confidence"] = joint_ci.results(out, a)
    out["outage_rate_history"] = disruption.poisson_rate_ci(int(a.num("on_dis_history_events")), a.num("on_dis_history_years"), a.num("ci_level"))
    return out


def flat_mc(row):
    """Flatten nested CI dicts into one CSV row."""
    out = {}
    for k, v in row.items():
        if isinstance(v, dict):
            out.update(flat_mc({f"{k}_{k2}": v2 for k2, v2 in v.items()}))
        else:
            out[k] = v
    return out


def headline_row(blk, x, label):
    return next(h for h in blk["headline"] if h["threshold"] == x and h["capex_label"] == label)


def ramp_rows(pt):
    """Phosphate 3 ramp off vs on, same draws: zero-capex and guidance breach at the high threshold, and frontiers."""
    x = pt["threshold_high"]
    cases = [(k, "off", pt["by_beta"][k]) for k in pt["by_beta"]] + [(k, "on", pt["p3_ramp"]["by_beta"][k]) for k in pt["p3_ramp"]["by_beta"]]
    cases += [("filing", "off", pt["sensitivity"]["filing_note_46_1_3"]["block"]), ("filing", "on", pt["p3_ramp"]["filing_note_46_1_3"])]
    rows = []
    for beta, ramp, blk in cases:
        z, g = blk["zero_capex"]["high"], headline_row(blk, x, "2026 guidance")["any_year"]
        row = {"beta": beta, "ramp": ramp, "zero_capex_p": z["p"], "zero_capex_lo": z["lo"], "zero_capex_hi": z["hi"],
               "guidance_p": g["p"], "guidance_lo": g["lo"], "guidance_hi": g["hi"]}
        for lim, f in blk["frontier"]["high"].items():
            row.update({f"frontier_{lim}_{k}": v for k, v in f.items()})
        rows.append(row)
    return rows


def write_outputs(out):
    m = out["metrics"]
    flat = {k: v for k, v in m.items() if not isinstance(v, dict)}
    flat.update({f"ebitda_cushion_{k}": v for k, v in m["ebitda_cushion"].items()})
    write_csv([{"metric": k, "value": v} for k, v in flat.items()], "credit_metrics.csv")
    write_csv(out["breakeven"], "credit_breakeven.csv")
    write_csv(out["maturities"], "credit_maturities.csv")
    write_csv(out["waterfall_at_guidance"], "credit_waterfall_guidance.csv")
    write_csv(out["funding_gap"]["breakeven"], "credit_funding_gap_breakeven.csv")
    mc = out["stochastic"]
    write_csv([flat_mc(r) for r in mc["capex_grid"]], "credit_mc_capex_grid.csv")
    write_csv([{k: v for k, v in r.items() if k != "n"} for r in mc["breach_curve"]["rows"]], "credit_mc_breach_curve.csv")
    write_csv([flat_mc(r) for r in mc["headline"]], "credit_mc_headline.csv")
    oa = out["output_analysis"]
    write_csv(oa["replication_curve"], "credit_replication_curve.csv")
    reg = out["regression_sensitivity"]
    write_csv([{"fit": k, "n": reg[k]["n"], "r2": reg[k]["r2"], **c} for k in ("uncapped", "capped")
               for c in reg[k]["coefficients"]], "credit_regression_sensitivity.csv")
    write_csv([flat_mc({"commodity": k, **v}) for k, v in out["input_diagnostics"].items()], "credit_input_diagnostics.csv")
    pt = out["passthrough"]
    write_csv([{"beta": r["beta"], **{k: v for k, v in row.items() if k != "n"}} for r in pt["surface_high"] for row in r["rows"]],
              "credit_passthrough_surface.csv")
    write_csv([{"beta": b, "threshold": k, "limit": lim, **f} for b, blk in pt["by_beta"].items() for k, lims in blk["frontier"].items()
               for lim, f in lims.items()], "credit_passthrough_frontier.csv")
    write_csv(ramp_rows(pt), "credit_p3_ramp.csv")
    nc = pt["named_capex"]
    write_csv([{"beta": b, "ramp": r, "case": name, "capex": row["capex"],
                **{f"{m}_{f}": row[m][f] for m in ("any_year_high", "any_year_low", "end_2030_high") for f in ("p", "lo", "hi")},
                "L2030_flat_prices": nc["deterministic_flat_prices"][name][f"L_path_{r}"][-1]}
               for b, by_r in nc["by_beta"].items() for r, rows in by_r.items() for name, row in rows.items()], "credit_named_capex.csv")
    segs = out["passthrough_regression"]["segments"]
    write_csv([{"segment": seg, "spec": spec, "quarters": " ".join(v["quarters"]), **v[spec]}
               for seg, v in segs.items() for spec in ("price_x_volume", "price_only")], "credit_passthrough_regression.csv")
    with open(RES / "credit.json", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(clean(out), indent=2, sort_keys=True) + "\n")


def breakeven_chart(inp, table):
    a = Assumptions()
    capex = np.arange(a.num("credit_chart_capex_low"), a.num("credit_chart_capex_high") + a.num("credit_chart_capex_step"),
                      a.num("credit_chart_capex_step"))
    curves, points = {}, []
    for i, (k, m) in enumerate(inp["multipliers"].items()):
        curves[f"x{m:.1f}"] = np.array([credit.waterfall(m * inp["ebitda"], c, inp)["L"][-1] for c in capex])
        points += [(i, r["breakeven_capex"], r["threshold"]) for r in table if r["scenario"] == k]
    (RES / "figures").mkdir(parents=True, exist_ok=True)
    plots.credit_breakeven(capex, curves, sorted(inp["thresholds"].values()),
                           (a.num("target_nd_ebitda_low", "policy"), a.num("target_nd_ebitda_high", "policy")),
                           inp["capex_guidance"], points, RES / "figures" / "credit_breakeven.png")


def main():
    out = build()
    write_outputs(out)
    credit_xlsx.build(RES / "maaden_credit_model.xlsx", credit.load_inputs(), out["breakeven"],
                      out["funding_gap"]["breakeven"], out["stochastic"]["capex_grid"], out["overnight"], out["passthrough"])
    inp = credit.load_inputs()
    breakeven_chart(inp, out["breakeven"])
    mc = out["stochastic"]
    plots.credit_mc_breach(mc["capex_grid"], inp["thresholds"], inp["capex_guidance"], mc["n_paths"],
                           RES / "figures" / "credit_mc_breach_vs_capex.png")
    plots.replication_curve(out["output_analysis"]["replication_curve"], out["output_analysis"]["target"],
                            RES / "figures" / "credit_replication_curve.png")
    diag, returns = credit_analysis.input_diagnostics()
    plots.qq_returns(returns, {k: v["lilliefors_p_value"] for k, v in diag.items()},
                     RES / "figures" / "credit_returns_qq.png")
    plots.credit_mc_curve(mc["breach_curve"]["rows"], mc["breach_curve"]["label"], sorted(inp["thresholds"].values()),
                          RES / "figures" / "credit_mc_breach_curve.png")
    plots.passthrough_breach(out["passthrough"], inp["capex_guidance"], RES / "figures" / "credit_passthrough.png")
    fr = []
    for b in out["passthrough"]["report"]:
        q = out["overnight"].get("q12_optimize" if b == 1.0 else f"q12_optimize__beta{b:.2f}")
        for r in (q or {}).get("frontier", []):
            if r["trigger"] is None and r["swap"] == 0 and r["hedge"] in (0.0, 0.75):
                for lim in out["passthrough"]["limits"]:
                    fr.append({"beta": b, "policy": "no policy" if r["hedge"] == 0 else "75% collar", "limit": lim, "s": r[f"gbm_{lim}"]})
    if fr:
        plots.frontier_by_passthrough(fr, out["passthrough"]["limits"], inp["capex_guidance"], RES / "figures" / "credit_frontier_by_passthrough.png")
    q12f = out["overnight"].get("q12_optimize__filing")
    if q12f:
        lims = out["passthrough"]["limits"]
        write_csv([{"config": r["config"], "n_paths": q12f["n_paths"], **{f"s_star_{lim}_{k}": (r.get(f"gbm_{lim}_range") or {}).get(k, r[f"gbm_{lim}"] if k == "ucb" else None)
                                                                 for lim in lims for k in ("ucb", "point", "lcb")}}
                   for r in q12f["frontier"]], "credit_q12_frontier_filing.csv")
    plots.passthrough_regression(out["passthrough_regression"], out["passthrough"]["grid"], RES / "figures" / "credit_passthrough_regression.png")
    print(f"wrote {RES / 'credit.json'} and credit tables")
    return out


if __name__ == "__main__":
    main()
