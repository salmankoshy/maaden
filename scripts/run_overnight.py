"""Heavy overnight items. Each writes results/overnight/<item>.json, tables and a figure. Never fetches data."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src import credit, credit_mc, overnight_plots as op, tail  # noqa: E402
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


ITEMS = [("q2_tail", q2_tail)]


def main():
    for name, fn in ITEMS:
        print(f"overnight {name}")
        fn()


if __name__ == "__main__":
    main()
