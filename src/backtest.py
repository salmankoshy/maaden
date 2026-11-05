"""Rolling-origin forecast backtest of GBM and OU price models."""
import numpy as np

from src import ou


def gbm_quantiles(p0, sigma_month, h, z):
    """Simulated price at h months under zero-drift GBM, from standard normal draws z; returns the draws."""
    return p0 * np.exp(-0.5 * sigma_month**2 * h + sigma_month * np.sqrt(h) * z)


def ou_draws(x0, phi, s, x_mean_lag, y_mean, h, z):
    """Simulated log real price at h months from a monthly AR(1) with coefficient phi and residual sd s.
    phi >= 1 falls back to a random walk with zero drift in log terms."""
    if phi >= 1:
        return x0 + s * np.sqrt(h) * z
    a = y_mean - phi * x_mean_lag
    theta = a / (1 - phi)
    return theta + (x0 - theta) * phi**h + s * np.sqrt((1 - phi**(2 * h)) / (1 - phi**2)) * z


def _ar1(x):
    y, lag = x[1:], x[:-1]
    phi = float(np.cov(lag, y, ddof=1)[0, 1] / np.var(lag, ddof=1))
    a = y.mean() - phi * lag.mean()
    return phi, float(lag.mean()), float(y.mean()), float((y - a - phi * lag).std(ddof=2))


def newey_west_se(hits, lags):
    """SE of the mean of a serially correlated series, Bartlett weights. lags = 0 is the plain SE."""
    e = np.asarray(hits, dtype=float) - np.mean(hits)
    n = len(e)
    v = (e @ e) / n
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    return float(np.sqrt(max(v, 0) / n))


def rolling(nominal, real_log, window, h, z, low, high):
    """Monthly origins with a full trailing window and a realized value h months later. nominal: price array; real_log: log
    real price array on the same dates. Returns hit series per model."""
    n = len(nominal)
    origins = np.arange(window, n - h)
    hits = {"gbm": [], "ou_kendall": [], "ou_raw": []}
    for o in origins:
        hist = np.log(nominal[o - window:o + 1])
        sigma = float(np.diff(hist).std(ddof=1))
        sims = gbm_quantiles(nominal[o], sigma, h, z)
        hits["gbm"].append(np.quantile(sims, low) <= nominal[o + h] <= np.quantile(sims, high))
        phi, m_lag, m_y, s = _ar1(real_log[o - window:o + 1])
        for name, p in (("ou_raw", phi), ("ou_kendall", ou.kendall(phi, window))):
            d = ou_draws(real_log[o], p, s, m_lag, m_y, h, z)
            hits[name].append(np.quantile(d, low) <= real_log[o + h] <= np.quantile(d, high))
    return origins, {k: np.array(v, dtype=float) for k, v in hits.items()}


def coverage_summary(hits, z_crit, lags):
    return {k: {"coverage": float(v.mean()), "se_newey_west": newey_west_se(v, lags),
                "lo": float(v.mean() - z_crit * newey_west_se(v, lags)), "hi": float(v.mean() + z_crit * newey_west_se(v, lags)),
                "n_origins": len(v)} for k, v in hits.items()}


def fan(nominal_hist, real_hist, deflator_future, horizon, z, low, high):
    """Fixed-origin fan chart in nominal terms for GBM, and real terms deflated to nominal with realized CPI for OU."""
    sigma = float(np.diff(np.log(nominal_hist)).std(ddof=1))
    phi, m_lag, m_y, s = _ar1(real_hist)
    out = {"gbm_lo": [], "gbm_hi": [], "ou_lo": [], "ou_hi": []}
    for h in range(1, horizon + 1):
        g = gbm_quantiles(nominal_hist[-1], sigma, h, z)
        o = np.exp(ou_draws(real_hist[-1], ou.kendall(phi, len(real_hist) - 1), s, m_lag, m_y, h, z)) * deflator_future[h - 1]
        out["gbm_lo"].append(float(np.quantile(g, low)))
        out["gbm_hi"].append(float(np.quantile(g, high)))
        out["ou_lo"].append(float(np.quantile(o, low)))
        out["ou_hi"].append(float(np.quantile(o, high)))
    return out
