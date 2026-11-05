"""Aluminium margin diagnostic behind docs/decisions.md section 26. Prints only; feeds nothing into the model."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import statsmodels.api as sm  # noqa: E402

from src.inputs import Assumptions  # noqa: E402


def main():
    a = Assumptions()
    fx = a.num("fx_sar_per_usd", "peg")
    df = a.df
    have = lambda key: set(df[df.key == key].period)
    quarters = sorted((have("al_ebitda") & have("al_realized_usd_t") & have("al_production_kmt")),
                      key=lambda p: (p[-2:], p[:2]))
    quarters = [q for q in quarters if q.startswith("Q")]
    e = np.array([a.num("al_ebitda", q) for q in quarters])
    # kmt x USD/t x SAR/USD / 1000 = SAR m
    x = np.array([a.num("al_realized_usd_t", q) * a.num("al_production_kmt", q) * fx / 1000 for q in quarters])
    fit = sm.OLS(e, sm.add_constant(x)).fit()
    ci = fit.conf_int()
    print("quarters:", quarters)
    print(f"slope {fit.params[1]:.3f} [{ci[1, 0]:.3f}, {ci[1, 1]:.3f}]; intercept {fit.params[0]:,.0f} [{ci[0, 0]:,.0f}, {ci[0, 1]:,.0f}]; R2 {fit.rsquared:.3f}; n {len(e)}")
    r = json.loads((ROOT / "results" / "results.json").read_text())
    c = r["calibration"]["unit_cost_c_usd_t"]
    q_bar = np.mean([a.num("al_production_kmt", q) for q in quarters])
    print(f"anchor: c {c:,.0f} USD/t, b {r['calibration']['basis_b']:.4f}; slope 1 by construction; intercept at mean production {-c * q_bar * fx / 1000:,.0f}")
    print("quarter  EBITDA  realized_x_prod  anchor_prediction  error")
    for q, ei, xi in zip(quarters, e, x):
        pred = xi - c * a.num("al_production_kmt", q) * fx / 1000
        print(f"{q}  {ei:7,.0f}  {xi:7,.0f}  {pred:7,.0f}  {pred - ei:+7,.0f}")
    print("alumina margin, realized - cost on production, SAR m:")
    for p in ("FY25", "Q1-26", "Q2-26"):
        rl, cost, prod = a.num("alumina_realized_usd_t", p), a.num("alumina_cost_usd_t", p), a.num("alumina_production_kmt", p)
        print(f"{p}: realized {rl:.0f}, cost {cost:.0f}, production {prod:,.0f} kmt, margin {(rl - cost) * prod * fx / 1000:+,.0f}")
    rl, cost, sold = a.num("alumina_realized_usd_t", "FY25"), a.num("alumina_cost_usd_t", "FY25"), a.num("alumina_sales_volume_kmt", "FY25")
    print(f"FY25 on sales volume {sold:,.0f} kmt: {(rl - cost) * sold * fx / 1000:+,.0f}")
    print("v0.1 back-test:", [(b["period"], round(b["predicted"]), round(b["actual"])) for b in r["backtest"]])


if __name__ == "__main__":
    main()
