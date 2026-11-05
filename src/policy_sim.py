"""Path-dependent debt roll-forward for policies. With no policy it reproduces credit.waterfall exactly."""
import numpy as np

from src.financials import leverage


def simulate(E, capex, inp, rate=None, trigger=None, defer=0.0, roic=0.0, lag=2):
    """E: (..., years). rate: scalar, or an array whose last axis is years.

    Deferral: at the start of year t, if last year's leverage is above trigger, defer defer x capex to a backlog; otherwise
    spend up to defer x capex of the backlog on top of plan. E falls by roic x the backlog at the end of year t - lag: that
    capex would have started earning lag years after its planned spend, and only earns lag years after its actual spend."""
    r = inp["r"] if rate is None else np.asarray(rate, dtype=float)
    n = len(inp["years"])
    E = np.asarray(E, dtype=float)
    liquid = inp["cash"] + inp["time_deposits"]
    shape = E.shape[:-1]
    D = np.empty(shape + (n + 1,))
    D[..., 0] = inp["borrowings"]
    earned, interest, tax, fcf, L = np.empty(E.shape), np.empty(E.shape), np.empty(E.shape), np.empty(E.shape), np.empty(E.shape)
    backlog = np.zeros(shape + (n,))
    spent = np.empty(E.shape)
    use_policy = defer > 0 and trigger is not None
    prev_L = np.full(shape, leverage(inp["borrowings"] - liquid, inp["ebitda"]))
    b = np.zeros(shape)
    for t in range(n):
        if use_policy:
            step = defer * capex
            moved = np.where(prev_L > trigger, step, -np.minimum(b, step))
            b = b + moved
            spent[..., t] = capex - moved
        else:
            spent[..., t] = capex
        backlog[..., t] = b
        lost = roic * backlog[..., t - lag] if t >= lag else 0.0
        earned[..., t] = E[..., t] - lost
        r_t = r if np.ndim(r) == 0 else r[..., t]
        interest[..., t] = r_t * D[..., t]
        tax[..., t] = inp["tau"] * np.maximum(earned[..., t] - inp["da"] - interest[..., t], 0)
        fcf[..., t] = earned[..., t] - interest[..., t] - tax[..., t] - spent[..., t] - inp["nci"]
        D[..., t + 1] = D[..., t] - fcf[..., t]
        L[..., t] = leverage(D[..., t + 1] - liquid, earned[..., t])
        prev_L = L[..., t]
    return {"E": earned, "D": D, "interest": interest, "tax": tax, "fcf": fcf, "L": L, "capex": spent, "backlog": backlog,
            "ebitda_forgone": E - earned}


def breach(sim, x):
    return (sim["L"] > x).any(axis=-1)
