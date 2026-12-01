"""Confidence intervals that respect antithetic pairing (audit F7, F8; decisions 61).

Paths j and j + n/2 are an antithetic pair, so only the n/2 pair units are independent. Proportions and means use
the pair-mean normal interval (credit_mc.pair_ci / pair_ci_mean). Quantiles and other non-linear statistics use a
percentile bootstrap that resamples whole pairs; it works when the sample holds +inf, where normal intervals do not."""
import numpy as np
from scipy import stats

from src import credit_mc


def pair_boot_ci(x, stat, n_boot, seed, tail):
    """Percentile CI for stat(x), resampling antithetic pairs together. x: 1-D, length even. Returns [lo, hi]."""
    x = np.asarray(x, dtype=float)
    half = len(x) // 2
    rng = np.random.default_rng(seed)
    draws = np.empty(n_boot)
    for b in range(n_boot):
        idx = rng.integers(0, half, half)
        draws[b] = stat(np.concatenate([x[idx], x[idx + half]]))
    lo, hi = np.quantile(draws, [tail, 1 - tail], method="inverted_cdf")
    return [float(lo), float(hi)]


def pair_boot_quantile_ci(x, q, n_boot, seed, tail):
    """Pair-bootstrap percentile CI for the ceil(q n)-th order statistic (the repo's quantile convention)."""
    def stat(v):
        s = np.sort(v)
        return s[int(np.ceil(q * len(s))) - 1]
    return pair_boot_ci(x, stat, n_boot, seed, tail)


def pair_boot_percentiles_ci(X, qs, n_boot, seed, tail):
    """CIs for np.percentile(X, qs, axis=0) over the path axis, resampling pairs. X: (n,) or (n, T).
    Returns lo, hi arrays shaped like np.percentile's output."""
    X = np.asarray(X, dtype=float)
    half = len(X) // 2
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n_boot):
        idx = rng.integers(0, half, half)
        draws.append(np.percentile(np.concatenate([X[idx], X[idx + half]]), qs, axis=0))
    draws = np.array(draws)
    return np.quantile(draws, tail, axis=0, method="inverted_cdf"), np.quantile(draws, 1 - tail, axis=0, method="inverted_cdf")


def mean_ci(values, z):
    return credit_mc.pair_ci_mean(np.asarray(values, dtype=float), z)


def curve_ci(max_l, xs, z):
    """Pair-mean CI of P(max L > x) at each x: list of [lo, hi]."""
    out = []
    for x in xs:
        r = credit_mc.pair_ci(max_l > x, z)
        out.append([r["lo"], r["hi"]])
    return out


def vrf_ci(se_without, df_without, se_with, df_with, tail):
    """Approximate CI for the variance reduction factor (se_without / se_with)^2 from an F interval on a ratio of two
    independent variance estimates with the given degrees of freedom. Exact only for normal samples; the estimates here
    are means of indicators or pair means, so treat it as a guide to precision."""
    if se_with <= 0 or se_without <= 0:
        return [None, None]
    vrf = (se_without / se_with) ** 2
    return [float(vrf / stats.f.ppf(1 - tail, df_without, df_with)), float(vrf / stats.f.ppf(tail, df_without, df_with))]


def chi2_n_range(s2, df, z, eps, tail):
    """Range of required n = z^2 s^2 / eps^2 when s^2 is a sample variance on df degrees of freedom (chi-square CI)."""
    lo_s2 = df * s2 / stats.chi2.ppf(1 - tail, df)
    hi_s2 = df * s2 / stats.chi2.ppf(tail, df)
    return [int(np.ceil(z**2 * lo_s2 / eps**2)), int(np.ceil(z**2 * hi_s2 / eps**2))]
