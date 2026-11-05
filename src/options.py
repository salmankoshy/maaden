"""Black-76 options on a futures price, zero-cost collars, and the geometric Asian closed form.
All prices are per unit of the underlying, discounted at r."""
import numpy as np
from scipy import stats
from scipy.optimize import brentq


def black76(F, K, sigma, T, r, kind):
    """Black-76 European price: BSM with dividend yield q = r, so the forward is the underlying."""
    if sigma * np.sqrt(T) == 0:
        intrinsic = max(F - K, 0.0) if kind == "call" else max(K - F, 0.0)
        return float(np.exp(-r * T) * intrinsic)
    v = sigma * np.sqrt(T)
    d1 = (np.log(F / K) + 0.5 * v**2) / v
    d2 = d1 - v
    df = np.exp(-r * T)
    if kind == "call":
        return float(df * (F * stats.norm.cdf(d1) - K * stats.norm.cdf(d2)))
    return float(df * (K * stats.norm.cdf(-d2) - F * stats.norm.cdf(-d1)))


def zero_cost_call_strike(F, floor_ratio, sigma, T, r, xtol=1e-11):
    """Call strike with call premium = premium of the put struck at floor_ratio * F."""
    target = black76(F, floor_ratio * F, sigma, T, r, "put")
    return float(brentq(lambda k: black76(F, k, sigma, T, r, "call") - target, F, F * 10, xtol=xtol))


def mc_terminal(F, sigma, T, z):
    """Futures price at T under the risk-neutral measure, where it is a martingale."""
    return F * np.exp(-0.5 * sigma**2 * T + sigma * np.sqrt(T) * z)


def collar_payoff(P, F, floor_ratio, call_ratio):
    """Per unit, for a producer: long put, short call. Strikes are ratios of the F at inception."""
    return np.maximum(floor_ratio * F - P, 0) - np.maximum(P - call_ratio * F, 0)


def geometric_asian(F, K, sigma, T, r, m, kind):
    """Closed form for a discretely monitored geometric average option on a driftless futures, at t_i = i T / m."""
    t = T * np.arange(1, m + 1) / m
    mean = np.log(F) - 0.5 * sigma**2 * t.mean()
    var = sigma**2 * np.minimum.outer(t, t).sum() / m**2
    v = np.sqrt(var)
    d1 = (mean + var - np.log(K)) / v
    d2 = d1 - v
    fwd = np.exp(mean + 0.5 * var)
    df = np.exp(-r * T)
    if kind == "call":
        return float(df * (fwd * stats.norm.cdf(d1) - K * stats.norm.cdf(d2)))
    return float(df * (K * stats.norm.cdf(-d2) - fwd * stats.norm.cdf(-d1)))


def monthly_paths(F, sigma, T, m, z):
    """z: (n, m). Driftless GBM at t_i = i T / m. Returns (n, m)."""
    dt = T / m
    return F * np.exp(np.cumsum(-0.5 * sigma**2 * dt + sigma * np.sqrt(dt) * z, axis=1))


def asian_mc(F, K, sigma, T, r, kind, z):
    """Arithmetic average option by MC, plain and with the geometric control variate. beta is the sample regression
    coefficient, so the CV estimate carries a small bias of order 1/n. Returns price, SE and the correlation."""
    m = z.shape[1]
    S = monthly_paths(F, sigma, T, m, z)
    A, G = S.mean(axis=1), np.exp(np.log(S).mean(axis=1))
    df = np.exp(-r * T)
    pay = (lambda x: np.maximum(x - K, 0)) if kind == "call" else (lambda x: np.maximum(K - x, 0))
    y, c = df * pay(A), df * pay(G)
    known = geometric_asian(F, K, sigma, T, r, m, kind)
    # A far out-of-the-money strike can leave no path in the money; then the control has no variance and beta is 0.
    var_c = np.var(c, ddof=1)
    beta = float(np.cov(y, c, ddof=1)[0, 1] / var_c) if var_c > 0 else 0.0
    adj = y - beta * (c - known)
    n = len(y)
    return {"plain": float(y.mean()), "plain_se": float(y.std(ddof=1) / np.sqrt(n)), "cv": float(adj.mean()),
            "cv_se": float(adj.std(ddof=1) / np.sqrt(n)), "geo_mc": float(c.mean()), "geo_se": float(c.std(ddof=1) / np.sqrt(n)),
            "geo_closed": known, "beta": beta, "corr": float(np.corrcoef(y, c)[0, 1]) if var_c > 0 and y.std() > 0 else 0.0}


def asian_zero_cost_call_strike(F, floor_ratio, sigma, T, r, z, xtol=1e-6):
    """Call strike with Asian call = Asian put at floor_ratio * F, on frozen draws z using the CV estimates."""
    target = asian_mc(F, floor_ratio * F, sigma, T, r, "put", z)["cv"]
    return float(brentq(lambda k: asian_mc(F, k, sigma, T, r, "call", z)["cv"] - target, F * 0.99, F * 10, xtol=xtol))


def bridge_monthly(P_start, P_end, sigma, m, z):
    """Brownian bridge of log price inside one annual step, conditional on both ends. z: (n, m - 1). Returns the m
    month-end prices, last column equal to P_end. Conditional on the end points the path needs no drift term."""
    n = z.shape[0]
    dt = 1.0 / m
    x0, x1 = np.log(P_start), np.log(P_end)
    out = np.empty((n, m))
    prev = x0 if np.ndim(x0) else np.full(n, x0)
    for i in range(1, m):
        left = 1.0 - (i - 1) * dt
        mean = prev + (x1 - prev) * dt / left
        var = sigma**2 * dt * (left - dt) / left
        prev = mean + np.sqrt(var) * z[:, i - 1]
        out[:, i - 1] = prev
    out[:, m - 1] = x1
    return np.exp(out)
