"""Pass-through regression: how much of a quarterly revenue move reached segment EBITDA, Q1-25..Q2-26.

Two specs per segment, both scaled so the slope reads as a pass-through share (1.0 = costs fixed):
- price_x_volume: EBITDA_q on realized price x production x FX (SAR m). Slope = d EBITDA / d revenue proxy.
- price_only: EBITDA_q on realized price, slope divided by the mean revenue slope (mean production x FX), so
  volume moves are left in the residual.
CIs are t intervals on n - 2 degrees of freedom. With 4-6 points these are reported as a finding, not used as
model inputs (docs/decisions.md, pass-through axis)."""
import numpy as np
from scipy import stats

from src.credit_mc import SEGMENTS, UNIT_TO_BASE, USD_TO_USD_M
from src.inputs import Assumptions


def _value(a, key, period):
    try:
        return a.row(key, period)
    except KeyError:
        return None


def segment_rows(a, ebitda_key, q_key, price_key, quarters):
    """Quarters that have all three rows. Returns (quarters, ebitda SAR m, price, quantity in base units)."""
    keep, e, p, q = [], [], [], []
    for qt in quarters:
        r_e, r_p, r_q = (_value(a, k, qt) for k in (ebitda_key, price_key, q_key))
        if r_e is None or r_p is None or r_q is None:
            continue
        keep.append(qt)
        e.append(a.sar_m(ebitda_key, qt))
        p.append(float(r_p.value))
        q.append(float(r_q.value) * UNIT_TO_BASE[r_q.unit])
    return keep, np.array(e), np.array(p), np.array(q)


def ols(x, y, level):
    n = len(x)
    X = np.column_stack([np.ones(n), x])
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ coef
    dof = n - 2
    s2 = resid @ resid / dof
    se = float(np.sqrt(s2 * np.linalg.inv(X.T @ X)[1, 1]))
    t = float(stats.t.ppf(0.5 + level / 2, dof))
    tss = float(((y - y.mean()) ** 2).sum())
    return {"slope": float(coef[1]), "se": se, "lo": float(coef[1] - t * se), "hi": float(coef[1] + t * se),
            "r2": float(1 - resid @ resid / tss), "n": n, "dof": dof}


def results(a=None):
    a = a or Assumptions()
    fx, level = a.num("fx_sar_per_usd", "peg"), a.num("ci_level")
    quarters = a.list("passthrough_calib_quarters")
    out = {"ci_level": level, "quarters_tried": quarters, "segments": {}}
    for ebitda_key, q_key, price_key, col in SEGMENTS:
        used, e, p, q = segment_rows(a, ebitda_key, q_key, price_key, quarters)
        rev = p * q * fx * USD_TO_USD_M
        slope_rev = q.mean() * fx * USD_TO_USD_M
        po = ols(p, e, level)
        po_scaled = {k: (v / slope_rev if k in ("slope", "se", "lo", "hi") else v) for k, v in po.items()}
        out["segments"][col] = {"ebitda_key": ebitda_key, "quarters": used,
                                "price_x_volume": ols(rev, e, level), "price_only": po_scaled,
                                "ci_contains_1": {"price_x_volume": None, "price_only": None}}
        for spec in ("price_x_volume", "price_only"):
            r = out["segments"][col][spec]
            out["segments"][col]["ci_contains_1"][spec] = bool(r["lo"] <= 1.0 <= r["hi"])
    return out
