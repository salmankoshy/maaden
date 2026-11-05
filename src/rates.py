"""Vasicek short rate, fitted to a monthly-mean overnight rate, and a pay-fixed swap on the floating share of debt."""
import numpy as np
import pandas as pd

from src.inputs import INPUTS, period_months


def load_monthly(filename, percent):
    """Monthly mean of a daily FRED snapshot, as a decimal rate. Blank days (holidays) are left out of the mean."""
    df = pd.read_csv(INPUTS / filename, parse_dates=["date"]).set_index("date")["value"]
    return df.resample("MS").mean() / percent


def fit_vasicek(series, dt):
    """OLS AR(1) on rate levels, mapped through the exact discretization. Requires 0 < phi < 1."""
    x = np.asarray(series, dtype=float)
    y, lag = x[1:], x[:-1]
    phi = float(np.cov(lag, y, ddof=1)[0, 1] / np.var(lag, ddof=1))
    if not 0 < phi < 1:
        raise ValueError(f"no mean reversion: phi = {phi}")
    a = y.mean() - phi * lag.mean()
    s = float((y - a - phi * lag).std(ddof=2))
    kappa = -np.log(phi) / dt
    return {"phi": phi, "kappa": float(kappa), "theta": float(a / (1 - phi)), "sigma": float(s * np.sqrt(2 * kappa / (1 - phi**2))),
            "half_life_years": float(np.log(2) / kappa), "n": len(y), "residual_sd": s}


def simulate_monthly(x0, kappa, theta, sigma, z, dt):
    """Exact transition. z: (n, steps). Returns the rate at steps 1..steps."""
    a = np.exp(-kappa * dt)
    vol = sigma * np.sqrt((1 - a**2) / (2 * kappa))
    out = np.empty(z.shape)
    x = np.full(z.shape[0], float(x0))
    for t in range(z.shape[1]):
        x = theta + (x - theta) * a + vol * z[:, t]
        out[:, t] = x
    return out


def annual_average(monthly, months_per_year):
    """Mean rate over each model year. (n, months) to (n, years)."""
    n, m = monthly.shape
    return monthly.reshape(n, m // months_per_year, months_per_year).mean(axis=2)


def zcb(r0, kappa, theta, sigma, T):
    """Vasicek zero coupon bond price with market price of risk 0."""
    B = (1 - np.exp(-kappa * T)) / kappa
    A = (theta - sigma**2 / (2 * kappa**2)) * (B - T) - sigma**2 * B**2 / (4 * kappa)
    return float(np.exp(A - B * r0))


def par_swap_rate(r0, kappa, theta, sigma, tenor):
    """Annual-pay par swap rate: (1 - P(0, n)) / sum P(0, i)."""
    p = [zcb(r0, kappa, theta, sigma, t) for t in range(1, tenor + 1)]
    return float((1 - p[-1]) / sum(p))


def base_reference(series, fy):
    """Mean rate over the fiscal year, the level embedded in the effective interest rate."""
    return float(series.loc[period_months(fy)].mean())


def effective_rate(s_annual, r_eff, floating, s0, swap_share=0.0, K=0.0):
    """All-in rate per year. Floating debt moves one for one with the short rate from s0. A share of it is swapped to fixed."""
    return r_eff + floating * (1 - swap_share) * (s_annual - s0) + floating * swap_share * (K - s0)
