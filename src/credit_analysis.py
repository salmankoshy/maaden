"""Output analysis, input-model diagnostics and regression sensitivity for the stochastic credit core.
Diagnostics only: nothing here feeds back into the Tier 2 model."""
import numpy as np
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.diagnostic import lilliefors
from statsmodels.tsa.stattools import adfuller

from src import ci_utils, credit, credit_mc
from src.inputs import Assumptions, load_prices


def load_settings(a=None):
    a = a or Assumptions()
    return {"pilot_n": int(a.num("credit_oa_pilot_n")), "abs_error": a.num("credit_oa_abs_error"),
            "rel_error": a.num("credit_oa_rel_error"), "compare_capex": a.num("credit_oa_compare_capex"),
            "second_seed": int(a.num("credit_oa_second_seed")),
            "replication_n": [int(x) for x in a.list("credit_oa_replication_n")], "tail": a.num("on_ci_tail")}


def breach_flags(E, capex, inp, x):
    return (credit_mc.leverage_paths(E, capex, inp) > x).any(axis=1)


def required_n(s2, z, eps):
    """Smallest n with z^2 s^2 / n <= eps^2."""
    return int(np.ceil(z**2 * s2 / eps**2))


def pilot_sample_size(inp, model, st, x):
    """Pilot on P(max L > x) at guidance capex. Sample sizes for absolute and relative error, with s^2 taken both from
    iid paths (p(1-p), n in paths) and from antithetic pair means (n in pairs, converted to paths)."""
    _, E = credit_mc.make_paths(inp, model, n_paths=st["pilot_n"])
    flags = breach_flags(E, inp["capex_guidance"], inp, x).astype(float)
    half = st["pilot_n"] // 2
    pairs = 0.5 * (flags[:half] + flags[half:])
    p, s2_pair, s2_iid = pairs.mean(), pairs.var(ddof=1), flags.var(ddof=1)
    z = model["z"]
    rel_eps = st["rel_error"] * p
    return {"n0": st["pilot_n"], "p_pilot": float(p), "s2_iid": float(s2_iid), "s2_pair_mean": float(s2_pair),
            "abs_error": st["abs_error"], "rel_error": st["rel_error"], "z": z,
            "required_paths_iid": {"absolute": required_n(s2_iid, z, st["abs_error"]), "relative": required_n(s2_iid, z, rel_eps)},
            "required_paths_antithetic": {"absolute": 2 * required_n(s2_pair, z, st["abs_error"]),
                                          "relative": 2 * required_n(s2_pair, z, rel_eps)},
            # F8: the pilot variance is itself an estimate; chi-square range of the required n (paths), 95%
            "required_paths_iid_range": {"absolute": ci_utils.chi2_n_range(s2_iid, st["pilot_n"] - 1, z, st["abs_error"], st["tail"]),
                                         "relative": ci_utils.chi2_n_range(s2_iid, st["pilot_n"] - 1, z, rel_eps, st["tail"])},
            "required_paths_antithetic_range": {k: [2 * v for v in ci_utils.chi2_n_range(s2_pair, half - 1, z, e, st["tail"])]
                                                for k, e in (("absolute", st["abs_error"]), ("relative", rel_eps))}}


def variance_reduction_report(inp, model, st, x):
    """SE with vs without antithetic at equal n; CRN paired-difference SE vs independent streams."""
    z, capex0, capex1 = model["z"], inp["capex_guidance"], st["compare_capex"]
    n = model["n_paths"]
    _, E = credit_mc.make_paths(inp, model)
    _, E_iid = credit_mc.make_paths(inp, model, antithetic=False)
    _, E_other = credit_mc.make_paths(inp, model, seed=st["second_seed"])
    anti = credit_mc.pair_ci(breach_flags(E, capex0, inp, x), z)
    plain_flags = breach_flags(E_iid, capex0, inp, x)
    plain_se = credit_mc.iid_se(plain_flags)
    b0, b1 = breach_flags(E, capex0, inp, x).astype(float), breach_flags(E, capex1, inp, x).astype(float)
    b1_other = breach_flags(E_other, capex1, inp, x)
    half = n // 2
    d = b1 - b0
    d_pairs = 0.5 * (d[:half] + d[half:])
    crn_se = float(d_pairs.std(ddof=1) / np.sqrt(half))
    indep_se = float(np.sqrt(anti["se"]**2 + credit_mc.pair_ci(b1_other, z)["se"]**2))
    return {"threshold": x, "n": n,
            "antithetic": {"capex": capex0, "p_antithetic": anti["p"], "se_antithetic": anti["se"],
                           "p_plain": float(np.mean(plain_flags)), "se_plain": plain_se,
                           "variance_reduction_factor": (plain_se / anti["se"])**2,
                           "variance_reduction_factor_ci": ci_utils.vrf_ci(plain_se, n - 1, anti["se"], half - 1, st["tail"])},
            "crn": {"capex_a": capex0, "capex_b": capex1, "difference_p": float(d.mean()), "se_crn_paired": crn_se,
                    "difference_p_independent": float(np.mean(b1_other) - anti["p"]), "se_independent": indep_se,
                    "variance_reduction_factor": (indep_se / crn_se)**2 if crn_se > 0 else None,
                    "variance_reduction_factor_ci": ci_utils.vrf_ci(indep_se, half - 1, crn_se, half - 1, st["tail"]),
                    "ci_crn": [float(d.mean() - z * crn_se), float(d.mean() + z * crn_se)]}}


def replication_curve(inp, model, st, x):
    rows = []
    for n in st["replication_n"]:
        _, E = credit_mc.make_paths(inp, model, n_paths=n)
        ci = credit_mc.pair_ci(breach_flags(E, inp["capex_guidance"], inp, x), model["z"])
        rows.append({"n": n, "p": ci["p"], "se": ci["se"], "half_width": model["z"] * ci["se"]})
    return rows


def _ou_fit(log_p):
    """AR(1) on log price: x_(t+1) = a + phi x_t + e. Half-life from phi, raw and bias-corrected."""
    y, lag = log_p[1:], log_p[:-1]
    fit = sm.OLS(y, sm.add_constant(lag)).fit()
    phi = float(fit.params[1])
    n = len(y)
    bias = -(1 + 3 * phi) / n
    corrected = phi - bias
    half = lambda f: float(-np.log(2) / np.log(f)) if 0 < f < 1 else float("inf")
    adf_stat, adf_p = adfuller(log_p, autolag="AIC", result_object=False)[:2]
    return {"phi": phi, "phi_se": float(fit.bse[1]), "n": n, "small_sample_bias": bias, "phi_bias_corrected": corrected,
            "half_life_months": half(phi), "half_life_months_bias_corrected": half(corrected),
            "adf_stat": float(adf_stat), "adf_p_value": float(adf_p)}


def variance_ratio(log_p, k):
    """Var(k-period overlapping log return) / (k x Var(1-period)). 1 under a random walk with independent steps."""
    r1 = np.diff(log_p)
    rk = log_p[k:] - log_p[:-k]
    return float(rk.var(ddof=1) / (k * r1.var(ddof=1)))


def input_diagnostics(a=None, price_df=None):
    """Normality of monthly log returns and AR(1)/OU on nominal log prices, on the Tier 2 fit window."""
    a = a or Assumptions()
    px = load_prices() if price_df is None else price_df
    window = px.loc[a.str("price_fit_start"):a.str("price_anchor_date"), credit_mc.COMMODITIES]
    k = int(a.num("months_per_year"))
    out, returns = {}, {}
    for c in credit_mc.COMMODITIES:
        lp = np.log(window[c].values)
        r = np.diff(lp)
        returns[c] = r
        z = (r - r.mean()) / r.std(ddof=1)
        ks = stats.kstest(z, "norm")
        lf_stat, lf_p = lilliefors(r, dist="norm")
        out[c] = {"n_returns": len(r), "skew": float(stats.skew(r)), "excess_kurtosis": float(stats.kurtosis(r)),
                  "ks_stat": float(ks.statistic), "ks_p_value_params_estimated_unadjusted": float(ks.pvalue),
                  "lilliefors_stat": float(lf_stat), "lilliefors_p_value": float(lf_p),
                  "lag1_autocorr_returns": float(np.corrcoef(r[:-1], r[1:])[0, 1]),
                  "variance_ratio_12m": variance_ratio(lp, k),
                  "sigma_monthly_x_sqrt12": float(r.std(ddof=1) * np.sqrt(k)),
                  "sigma_from_12m_overlapping": float((lp[k:] - lp[:-k]).std(ddof=1)), "ou": _ou_fit(lp)}
    return out, returns


def regression_sensitivity(inp, model):
    """OLS of L_2030 on each commodity's standardized five-year price shock. Y = b0 + sum b_l X_l, guidance capex.
    Paths with EBITDA_2030 <= 0 have infinite L and cannot enter OLS; they are counted and excluded. CIs clustered on
    antithetic pairs. A second fit caps L to show how far the far tail drives the coefficients."""
    Z, E = credit_mc.make_paths(inp, model)
    shocks = credit_mc.correlate(Z, model["chol"])
    X = shocks.sum(axis=1) / np.sqrt(shocks.shape[1])
    L = credit_mc.leverage_paths(E, inp["capex_guidance"], inp)[:, -1]
    groups = np.tile(np.arange(len(L) // 2), 2)
    keep = np.isfinite(L)
    cap = Assumptions().num("credit_reg_cap_x")

    def fit(y, mask):
        m = sm.OLS(y[mask], sm.add_constant(X[mask])).fit(cov_type="cluster", cov_kwds={"groups": groups[mask]})
        ci = m.conf_int(alpha=1 - Assumptions().num("ci_level"))
        names = ["intercept"] + credit_mc.COMMODITIES
        return {"r2": float(m.rsquared), "n": int(mask.sum()),
                "coefficients": [{"term": t, "b": float(m.params[i]), "lo": float(ci[i, 0]), "hi": float(ci[i, 1])}
                                 for i, t in enumerate(names)]}

    # A path with EBITDA <= 0 is the worst outcome, so the capped fit keeps it at the cap instead of dropping it.
    capped = np.minimum(L, cap)
    return {"capex": inp["capex_guidance"], "n_paths": len(L), "paths_excluded_infinite_L": int((~keep).sum()),
            "cap_x": cap, "uncapped": fit(L, keep), "capped": fit(capped, np.ones(len(L), dtype=bool))}


def results(inp, a=None, model=None):
    a = a or Assumptions()
    model = model or credit_mc.load_model(a)
    st = load_settings(a)
    x = inp["thresholds"]["high"]
    return {"target": f"P(max L > {x}) at capex = 2026 guidance",
            "pilot": pilot_sample_size(inp, model, st, x),
            "variance_reduction_report": variance_reduction_report(inp, model, st, x),
            "replication_curve": replication_curve(inp, model, st, x)}
