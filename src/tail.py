"""Tail metrics on simulated leverage and cash flow, and the reverse stress test."""
import numpy as np

from src import ci_utils, credit, credit_mc


def var_order(x, q):
    """q-quantile as the ceil(q n)-th order statistic. Works with +inf, which interpolation does not."""
    s = np.sort(np.asarray(x, dtype=float))
    return float(s[int(np.ceil(q * len(s))) - 1])


def expected_shortfall(x, q):
    """Mean of the worst ceil((1-q) n) values. +inf if any of them is +inf."""
    s = np.sort(np.asarray(x, dtype=float))
    k = int(np.ceil((1 - q) * len(s)))
    tail = s[-k:]
    return float("inf") if np.isinf(tail).any() else float(tail.mean())


def order_stat_ci(x, q, z):
    """Distribution-free CI for a quantile from binomial order statistics. Approximate under antithetic pairing."""
    s = np.sort(np.asarray(x, dtype=float))
    n = len(s)
    half = z * np.sqrt(n * q * (1 - q))
    return [float(s[max(int(np.floor(n * q - half)) - 1, 0)]), float(s[min(int(np.ceil(n * q + half)) - 1, n - 1)])]


def pair_bootstrap_ci(x, stat, n_boot, seed, level_z):
    """Normal-approximation CI for stat(x), resampling antithetic pairs together."""
    half = len(x) // 2
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n_boot):
        idx = rng.integers(0, half, half)
        draws.append(stat(np.concatenate([x[idx], x[idx + half]])))
    se = float(np.std(draws, ddof=1))
    return se, [stat(x) - level_z * se, stat(x) + level_z * se]


def breach_curve(max_l, xs):
    return [float((max_l > x).mean()) for x in xs]


def _crossed(E, capex, inp, x):
    return (credit.waterfall(E, capex, inp)["L"] > x).any(axis=-1)


def reverse_stress(E, capex, inp, x, tol):
    """Smallest uniform haircut h in [0, 1] with max_t L_t((1-h) E) > x, per path. Vectorized bisection. Zero means
    the path already crosses x with no haircut."""
    E = np.atleast_2d(np.broadcast_to(E, np.shape(E)[:-1] + (len(inp["years"]),) if np.ndim(E) else (len(inp["years"]),)))
    lo, hi = np.zeros(len(E)), np.ones(len(E))
    done = _crossed(E, capex, inp, x)
    hi[done] = 0.0
    while (hi - lo).max() > tol:
        mid = 0.5 * (lo + hi)
        c = _crossed(E * (1 - mid)[:, None], capex, inp, x)
        hi = np.where(c, mid, hi)
        lo = np.where(c, lo, mid)
    return hi


def reverse_stress_year1_closed_form(ebitda, inp, x):
    """Haircut at zero capex when the first year binds. Solves (D1 - liquid) / E' = x for E', with the tax floor:
    no tax: D1 = D0 (1 + r) - E' + nci. With tax: D1 = D0 (1 + r) - E' (1 - tau) - tau (da + r D0) + nci."""
    d0, r, tau = inp["borrowings"], inp["r"], inp["tau"]
    liquid = inp["cash"] + inp["time_deposits"]
    e_star = (d0 * (1 + r) + inp["nci"] - liquid) / (x + 1)
    if e_star - inp["da"] - r * d0 > 0:
        e_star = (d0 * (1 + r) - tau * (inp["da"] + r * d0) + inp["nci"] - liquid) / (x + 1 - tau)
    return 1 - e_star / ebitda


def capex_row(E, capex, inp, settings):
    w = credit.waterfall(E, capex, inp)
    L, q = w["L"], settings["q"]
    max_l, l30 = L.max(axis=1), L[:, -1]
    cap = settings["cap"]
    capped = np.minimum(l30, cap)
    nd_fy25 = (w["D"][:, -1] - inp["cash"] - inp["time_deposits"]) / inp["ebitda"]
    cum_fcf = w["fcf"].sum(axis=1)
    z, nb, seed = settings["z"], settings["n_boot"], settings["seed"]
    tl = settings["tail"]
    es_stat = lambda v: expected_shortfall(v, q)
    es_capped_se, es_capped_ci = pair_bootstrap_ci(capped, es_stat, nb, seed, z)
    h = reverse_stress(E, capex, inp, settings["x_stress"], settings["tol"])
    pq = lambda v, p: ci_utils.pair_boot_quantile_ci(v, p, nb, seed, tl)
    return {
        "capex": float(capex),
        # F7: quantile CIs resample antithetic pairs (percentile bootstrap); the iid order-statistic interval is kept for comparison
        "covenant_level_q95_max_L": var_order(max_l, q), "covenant_level_q95_ci": pq(max_l, q),
        "covenant_level_q95_ci_iid_orderstat": order_stat_ci(max_l, q, z),
        "var95_L2030": var_order(l30, q), "var95_L2030_ci": pq(l30, q), "es95_L2030_uncapped": expected_shortfall(l30, q),
        "share_L2030_infinite": float(np.isinf(l30).mean()), "share_L2030_infinite_ci": credit_mc.pair_ci(np.isinf(l30), z),
        "es95_L2030_capped": expected_shortfall(capped, q), "es95_L2030_capped_se": es_capped_se,
        "es95_L2030_capped_ci": es_capped_ci, "var95_L2030_capped": var_order(capped, q), "var95_L2030_capped_ci": pq(capped, q),
        "es95_nd2030_over_fy25_ebitda": expected_shortfall(nd_fy25, q),
        "es95_nd2030_over_fy25_ebitda_ci": ci_utils.pair_boot_ci(nd_fy25, es_stat, nb, seed, tl),
        "cfar_p5_cumulative_fcf": float(var_order(cum_fcf, 1 - q)), "cfar_ci": pq(cum_fcf, 1 - q),
        "cfar_ci_iid_orderstat": order_stat_ci(cum_fcf, 1 - q, z),
        "mean_cumulative_fcf": float(cum_fcf.mean()), "mean_cumulative_fcf_ci": ci_utils.mean_ci(cum_fcf, z),
        "reverse_stress_flat": float(reverse_stress(inp["ebitda"], capex, inp, settings["x_stress"], settings["tol"])[0]),
        "reverse_stress_path_p5": float(np.percentile(h, 5)), "reverse_stress_path_median": float(np.median(h)),
        "reverse_stress_path_p5_ci": ci_utils.pair_boot_ci(h, lambda v: np.percentile(v, 5), nb, seed, tl),
        "reverse_stress_path_median_ci": ci_utils.pair_boot_ci(h, np.median, nb, seed, tl),
        "share_paths_breach_without_haircut": float((h == 0).mean()),
        "share_paths_breach_without_haircut_ci": credit_mc.pair_ci(h == 0, z),
        "breach_curve": breach_curve(max_l, settings["xs"]), "breach_curve_ci": ci_utils.curve_ci(max_l, settings["xs"], z),
    }
