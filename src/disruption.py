"""Compound Poisson export outages on aluminium and DAP volumes. Events are independent by commodity."""
import numpy as np

from src import credit_mc

COMMODITIES = ("aluminum", "dap")


def predraw(n_paths, n_events, rng):
    """Unit-rate exponential gaps and uniform duration draws, per commodity. Scaling these later keeps paths comparable
    across lambda, mean and duration law. Gaps have numpy scale = 1, so scale = mean is applied on use."""
    return {c: {"gaps": rng.exponential(scale=1.0, size=(n_paths, n_events)), "u": rng.random((n_paths, n_events))} for c in COMMODITIES}


def durations_months(u, mean, law):
    """Exponential with scale = mean, or symmetric triangular on (0, 2 mean), by inverse CDF of the same uniform."""
    if law == "exponential":
        return -mean * np.log1p(-u)
    if law == "triangular":
        return 2 * mean * np.where(u < 0.5, np.sqrt(u / 2), 1 - np.sqrt((1 - u) / 2))
    raise ValueError(law)


def arrival_years(gaps, lam):
    """Event times in years; rate lam per year means mean gap 1 / lam."""
    return np.cumsum(gaps, axis=1) / lam


def event_count(arrivals, horizon):
    return (arrivals < horizon).sum(axis=1)


def months_by_year(starts, dur_months, n_years, months_per_year):
    """Months of outage per year. An event runs from its start for its duration; overlaps add and each year is capped at
    a full year. Events are cut at the horizon. Returns (n, n_years)."""
    active = starts < n_years
    used = np.flatnonzero(active.any(axis=0))
    s = starts[:, used]
    e = s + dur_months[:, used] / months_per_year
    a = active[:, used]
    out = np.empty((starts.shape[0], n_years))
    for t in range(n_years):
        overlap = np.clip(np.minimum(e, t + 1) - np.maximum(s, t), 0, None)
        out[:, t] = np.minimum((overlap * a).sum(axis=1), 1.0) * months_per_year
    return out


def lost_ebitda(P, model, drawn, lam, mean, law, haircut, n_years, months_per_year):
    """SAR m lost per year. Revenue basis: lost volume x realized price with costs fixed, so the full lost revenue
    reaches EBITDA. Uses the revenue slope rev_sens, not the pass-through-scaled sens: an outage removes volume,
    and with costs fixed during the outage the lost revenue is lost EBITDA whatever beta is. lam = 0 is exactly zero."""
    out = np.zeros(P.shape[:2])
    if lam == 0:
        return out
    for c in COMMODITIES:
        i = credit_mc.COMMODITIES.index(c)
        d = drawn[c]
        months = months_by_year(arrival_years(d["gaps"], lam), durations_months(d["u"], mean, law), n_years, months_per_year)
        out += haircut * (months / months_per_year) * model["rev_sens"][i] * P[:, :, i]
    return out


def poisson_rate_ci(events, years, ci_level):
    """Exact (Garwood) interval for a Poisson rate from `events` in `years`: chi-square quantiles on 2k and 2k + 2."""
    from scipy.stats import chi2
    alpha = 1 - ci_level
    lo = chi2.ppf(alpha / 2, 2 * events) / (2 * years) if events > 0 else 0.0
    hi = chi2.ppf(1 - alpha / 2, 2 * events + 2) / (2 * years)
    return {"events": events, "years": years, "rate": events / years, "lo": float(lo), "hi": float(hi), "method": "Garwood exact"}
