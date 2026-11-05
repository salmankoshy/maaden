"""Ornstein-Uhlenbeck alternative price model on real log prices."""
import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import adfuller

from src import credit, credit_mc
from src.inputs import INPUTS, period_months


def load_cpi(path=None):
    """Monthly CPI from the committed FRED snapshot. Blank months stay blank here; see fill_cpi_gaps."""
    df = pd.read_csv(path or INPUTS / "cpi_monthly.csv", parse_dates=["date"])
    return df.set_index("date")["value"]


def fill_cpi_gaps(cpi):
    """Log-linear interpolation of interior gaps (logged in docs/decisions.md). Trailing months are not extrapolated."""
    return np.exp(np.log(cpi).interpolate(method="linear", limit_area="inside"))


def real_log_prices(prices, cpi, base_period):
    """log(P / CPI) with CPI rebased to base_period = 1, on months where both exist. So values are in base-period money."""
    filled = fill_cpi_gaps(cpi)
    base = filled.loc[period_months(base_period)].mean()
    real = prices.div(filled.reindex(prices.index) / base, axis=0)
    return np.log(real.dropna())


def half_life(phi, dt=1.0):
    return float(-np.log(2) * dt / np.log(phi)) if 0 < phi < 1 else float("inf")


def kendall(phi_hat, n):
    """phi_c = phi_hat + (1 + 3 phi_hat) / n."""
    return phi_hat + (1 + 3 * phi_hat) / n


def fit_ar1(x):
    """OLS x_(t+1) = a + phi x_t + e. Returns raw and Kendall-corrected phi; theta and residual sd under each."""
    x = np.asarray(x, dtype=float)
    y, lag = x[1:], x[:-1]
    phi = float(np.cov(lag, y, ddof=1)[0, 1] / np.var(lag, ddof=1))
    n = len(y)
    out = {"n": n, "phi_hat": phi, "phi_c": kendall(phi, n), "adf_p_value": float(adfuller(x, autolag="AIC", result_object=False)[1])}
    for tag, p in (("hat", phi), ("c", out["phi_c"])):
        a = y.mean() - p * lag.mean()
        out[f"theta_{tag}"] = float(a / (1 - p)) if p < 1 else None
        out[f"s_{tag}"] = float((y - a - p * lag).std(ddof=2))
    return out


def bootstrap_half_life(x, n_boot, rng, level_z_tail):
    """Residual bootstrap of the AR(1); each resample is refit and Kendall-corrected. Percentile CI on the half-life
    in steps; +inf when a resample has phi >= 1. level_z_tail: lower tail probability, e.g. 0.025."""
    x = np.asarray(x, dtype=float)
    fit = fit_ar1(x)
    a = x[1:].mean() - fit["phi_hat"] * x[:-1].mean()
    e = x[1:] - a - fit["phi_hat"] * x[:-1]
    e = e - e.mean()
    n = len(e)
    draws = rng.choice(e, (n_boot, n))
    phis = np.empty(n_boot)
    for b in range(n_boot):
        s = np.empty(n + 1)
        s[0] = x[0]
        for t in range(n):
            s[t + 1] = a + fit["phi_hat"] * s[t] + draws[b, t]
        y, lag = s[1:], s[:-1]
        phis[b] = kendall(np.cov(lag, y, ddof=1)[0, 1] / np.var(lag, ddof=1), n)
    hl = np.array([half_life(p) for p in phis])
    return {"half_life_lo": float(np.quantile(hl, level_z_tail, method="inverted_cdf")),
            "half_life_median": float(np.quantile(hl, 0.5, method="inverted_cdf")),
            "half_life_hi": float(np.quantile(hl, 1 - level_z_tail, method="inverted_cdf")),
            "share_resamples_no_reversion": float((phis >= 1).mean())}


def continuous_params(phi, s, dt):
    """Map monthly AR(1) (phi, residual sd s) to OU (kappa, sigma) per year. Exact for the discretized OU."""
    kappa = -np.log(phi) / dt
    return float(kappa), float(s * np.sqrt(2 * kappa / (1 - phi**2)))


def step(x, theta, kappa, sigma, z, dt):
    """Exact OU transition. sigma = 0 is deterministic decay to theta."""
    a = np.exp(-kappa * dt)
    return theta + (x - theta) * a + sigma * np.sqrt((1 - a**2) / (2 * kappa)) * z


def simulate_log(x0, theta, kappa, sigma, z, dt):
    """z: (n, T). Returns x at steps 1..T, (n, T)."""
    out = np.empty(z.shape)
    x = np.full(z.shape[0], float(x0))
    for t in range(z.shape[1]):
        x = step(x, theta, kappa, sigma, z[:, t], dt)
        out[:, t] = x
    return out


def fit_model(a, px, cpi, spec="c"):
    """Fit each commodity on the Tier 2 window in real terms. spec 'c' uses phi_c, 'hat' the raw phi. A series with phi >= 1
    under the chosen spec has no mean reversion and falls back to a real zero-drift GBM at that series' sigma."""
    window = px.loc[a.str("price_fit_start"):a.str("price_anchor_date"), credit_mc.COMMODITIES]
    x = real_log_prices(window, cpi, credit.FY)
    dt = 1 / a.num("months_per_year")
    params, resid = {}, []
    for c in credit_mc.COMMODITIES:
        f = fit_ar1(x[c].values)
        phi, s, theta = f[f"phi_{spec}"], f[f"s_{spec}"], f[f"theta_{spec}"]
        reverts = phi < 1
        kappa, sigma = continuous_params(phi, s, dt) if reverts else (None, float(s / np.sqrt(dt)))
        params[c] = {**f, "spec": spec, "phi_used": phi, "mean_reverting": bool(reverts), "kappa": kappa, "sigma": sigma,
                     "theta_used": theta if reverts else None, "half_life_months": half_life(phi)}
        lag, y = x[c].values[:-1], x[c].values[1:]
        resid.append(y - phi * lag - (y.mean() - phi * lag.mean()))
    return {"params": params, "corr": np.corrcoef(np.array(resid)), "start": str(x.index[0].date()), "end": str(x.index[-1].date())}


def simulate_prices(Z, model, fitted):
    """Annual real prices from the FY25 Pink Sheet average, on the same standard normals Z as GBM (CRN)."""
    shocks = Z @ np.linalg.cholesky(fitted["corr"]).T
    out = np.empty(Z.shape)
    for i, c in enumerate(credit_mc.COMMODITIES):
        p = fitted["params"][c]
        x0 = np.log(model["p0"][i])
        if p["mean_reverting"]:
            out[:, :, i] = np.exp(simulate_log(x0, p["theta_used"], p["kappa"], p["sigma"], shocks[:, :, i], 1.0))
        else:
            s = p["sigma"]
            out[:, :, i] = np.exp(x0 + np.cumsum(-0.5 * s**2 + s * shocks[:, :, i], axis=1))
    return out
