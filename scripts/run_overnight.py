"""Heavy overnight items. Each writes results/overnight/<item>.json, tables and a figure. Never fetches data."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src import corporate, credit, credit_mc, importance, overnight_plots as op, tail  # noqa: E402
from src.inputs import Assumptions  # noqa: E402
from src.report_utils import save_item  # noqa: E402

RES = ROOT / "results"
FIG = RES / "figures"
TAB = RES / "tables"


def ctx():
    a = Assumptions()
    inp, model = credit.load_inputs(a), credit_mc.load_model(a)
    grid = credit_mc._grid(a, "on_capex_low", "on_capex_high", "on_capex_step")
    return a, inp, model, grid


def table(rows, name):
    TAB.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(TAB / name, index=False, lineterminator="\n")


def q2_tail():
    a, inp, model, grid = ctx()
    _, E = credit_mc.make_paths(inp, model)
    xs = model["curve_x"]
    st = {"q": a.num("on_tail_q"), "cap": a.num("on_tail_cap_x"), "z": model["z"], "n_boot": int(a.num("on_tail_n_boot")),
          "seed": model["seed"], "x_stress": inp["thresholds"]["high"], "tol": a.num("on_tail_tol"), "xs": xs}
    rows = [tail.capex_row(E, c, inp, st) for c in grid]
    closed = tail.reverse_stress_year1_closed_form(inp["ebitda"], inp, inp["thresholds"]["high"])
    save_item("q2_tail", {"x_grid": xs, "q": st["q"], "cap_x": st["cap"], "n_paths": model["n_paths"], "rows": rows,
                          "reverse_stress_zero_capex_closed_form": closed})
    table([{k: v for k, v in r.items() if k != "breach_curve"} for r in rows], "q2_tail_metrics.csv")
    table([{"capex": r["capex"], **{f"x{x:.2f}": p for x, p in zip(xs, r["breach_curve"])}} for r in rows], "q2_breach_surface.csv")
    op.tail_figure(rows, xs, inp["capex_guidance"], FIG / "q2_tail.png")


def q3_corporate():
    a, inp, model, grid = ctx()
    _, E = credit_mc.make_paths(inp, model)
    quarters = a.list("on_corp_quarters")
    q = np.array([a.sar_m("corporate_ebitda", p) for p in quarters])
    n, T = E.shape
    gaps = corporate.annual_gaps(q, n, T, int(a.num("on_quarters_per_year")), np.random.default_rng([model["seed"], 3]))
    E_alt = corporate.replace_gap(E, model["corporate"], gaps)
    x, z = inp["thresholds"]["high"], model["z"]
    rows = []
    for c in grid:
        base = (credit.waterfall(E, c, inp)["L"] > x).any(axis=1)
        alt = (credit.waterfall(E_alt, c, inp)["L"] > x).any(axis=1)
        rows.append({"capex": float(c), "p_fixed": float(base.mean()), "p_resampled": float(alt.mean()),
                     **{f"diff_{k}": v for k, v in credit_mc.pair_diff_ci(alt, base, z).items()}})
    save_item("q3_corporate", {"quarters": quarters, "quarterly_gaps": q, "fixed_gap": model["corporate"],
                               "annual_mean_implied": q.mean() * a.num("on_quarters_per_year"),
                               "annual_gap_mean": gaps.mean(), "annual_gap_sd": gaps.std(), "threshold": x, "rows": rows})
    table(rows, "q3_corporate.csv")
    op.corporate_figure(rows, x, inp["capex_guidance"], FIG / "q3_corporate.png")


def q4_importance():
    a, inp, model, grid = ctx()
    pilot, n, z, seed = int(a.num("on_is_pilot_n")), int(a.num("on_is_n")), model["z"], model["seed"]
    x, alt = inp["thresholds"]["high"], a.num("on_is_x_alt")
    rows = [importance.compare(c, inp, model, x, pilot, n, seed, z) for c in grid if c <= a.num("on_is_capex_high")]
    conforming = importance.compare(0.0, inp, model, alt, pilot, n, seed, z)
    meets = [r["capex"] for r in rows if r["crude"]["hi"] < 0.05]
    save_item("q4_importance", {"rows_x3": rows, "conforming_case_x5_capex0": conforming,
                                "capex_points_with_crude_below_5pct_at_x3": meets})
    table([{"capex": r["capex"], "x": r["x"], "p_is": r["is"]["p"], "se_is": r["is"]["se"], "p_crude": r["crude"]["p"],
            "se_crude": r["crude"]["se"], "se_ratio": r["se_ratio_crude_over_is"],
            "effective_sample_size": r["is"]["effective_sample_size"]} for r in rows + [conforming]], "q4_importance.csv")
    op.importance_figure(rows, x, FIG / "q4_importance.png")


ITEMS = [("q2_tail", q2_tail), ("q3_corporate", q3_corporate), ("q4_importance", q4_importance)]


def main():
    for name, fn in ITEMS:
        print(f"overnight {name}")
        fn()


if __name__ == "__main__":
    main()
