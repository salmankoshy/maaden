"""Aluminium collars rolled annually on simulated price paths. Payoffs are SAR m and enter EBITDA."""
import numpy as np

from src import credit, credit_mc, options

AL = credit_mc.COMMODITIES.index("aluminum")


def strikes(a, inp, model, spot):
    """Black-76 zero-cost collar at spot. Priced under Q; ratios apply at every annual roll, because the ratio of the
    zero-cost call strike to F does not depend on F."""
    sigma, r, floor = model["sigma"][AL], inp["r"], a.num("on_collar_floor")
    T = a.num("on_collar_tenor_years")
    k_c = options.zero_cost_call_strike(spot, floor, sigma, T, r)
    return {"F0": spot, "floor_ratio": floor, "sigma": float(sigma), "r": r, "T": T, "K_put": floor * spot, "K_call": k_c,
            "call_ratio": k_c / spot, "put_premium": options.black76(spot, floor * spot, sigma, T, r, "put"),
            "call_premium": options.black76(spot, k_c, sigma, T, r, "call")}


def forwards(P, model):
    """Price at each annual roll: the previous model year's price, starting from the model's P0."""
    al = P[:, :, AL]
    return np.concatenate([np.full((len(al), 1), model["p0"][AL]), al[:, :-1]], axis=1), al


def hedge_cash(P, model, floor_ratio, call_ratio, ratio):
    """Annual collar P&L in SAR m on ratio x FY25 aluminium production. Settles on the model's annual price."""
    F, al = forwards(P, model)
    return ratio * model["q_fx"][AL] * options.collar_payoff(al, F, floor_ratio, call_ratio)


def legs(P, model, floor_ratio, call_ratio):
    """Put gain and call loss per unit of hedge ratio, SAR m per year on full production."""
    F, al = forwards(P, model)
    return model["q_fx"][AL] * np.maximum(floor_ratio * F - al, 0), model["q_fx"][AL] * np.maximum(al - call_ratio * F, 0)


def analytic_leg(model, floor_ratio, sigma, T):
    """Expected put leg per year on full production under zero-drift GBM, SAR m: q p0 E[max(floor - R, 0)], R the annual
    gross return, independent of the strike reset. The call leg has the same expectation at the zero-cost strike."""
    return float(model["q_fx"][AL] * model["p0"][AL] * options.black76(1.0, floor_ratio, sigma, T, 0.0, "put"))


def evaluate(E, cash_unit, ratios, grid, inp, x, z):
    """Paired breach difference vs no hedge, per capex and hedge ratio. cash_unit is P&L at ratio 1."""
    rows = []
    for c in grid:
        base = (credit.waterfall(E, c, inp)["L"] > x).any(axis=1)
        for h in ratios:
            f = (credit.waterfall(E + h * cash_unit, c, inp)["L"] > x).any(axis=1)
            rows.append({"capex": float(c), "ratio": float(h), "p": float(f.mean()), **credit_mc.pair_diff_ci(f, base, z)})
    return rows


def pnl_summary(cash_unit, put, call, ratios, z):
    """Expected P&L under P, floor gain and upside given up, SAR m per year, with pair-mean CIs."""
    out = []
    zero = np.zeros(len(cash_unit))
    for h in ratios:
        pnl = credit_mc.pair_diff_ci(h * cash_unit.mean(axis=1), zero, z)
        up = credit_mc.pair_diff_ci(h * call.mean(axis=1), zero, z)
        fl = credit_mc.pair_diff_ci(h * put.mean(axis=1), zero, z)
        out.append({"ratio": float(h), "pnl_per_year": pnl, "upside_given_up_per_year": up, "floor_gain_per_year": fl,
                    "share_years_call_exercised": float((call > 0).mean()), "share_years_put_exercised": float((put > 0).mean())})
    return out
