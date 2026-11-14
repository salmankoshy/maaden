"""Credit core results: results/credit.json, results/tables/*.csv, Excel model, figures. Never fetches data."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src import credit, credit_analysis, credit_mc, credit_xlsx, plots  # noqa: E402
from src.inputs import Assumptions  # noqa: E402
from src.report_utils import clean, git_hash, load_items, out_root, set_out_dir_from_argv  # noqa: E402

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
    return {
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
        "overnight": load_items(),
    }


def flat_mc(row):
    """Flatten nested CI dicts into one CSV row."""
    out = {}
    for k, v in row.items():
        if isinstance(v, dict):
            out.update(flat_mc({f"{k}_{k2}": v2 for k2, v2 in v.items()}))
        else:
            out[k] = v
    return out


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
                      out["funding_gap"]["breakeven"], out["stochastic"]["capex_grid"], out["overnight"])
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
    print(f"wrote {RES / 'credit.json'} and credit tables")
    return out


if __name__ == "__main__":
    main()
