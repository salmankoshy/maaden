"""Stochastic credit core: correlated zero-drift GBM prices drive segment EBITDA, then the Tier 1 waterfall."""
import numpy as np

from src import credit, prices
from src.draws import make_draws
from src.inputs import KMT_TO_T, Assumptions, load_prices, mean_price

KOZ_TO_OZ = 1_000.0  # unit conversion for the 'koz' unit string
USD_TO_USD_M = 1e-6  # unit conversion to USD m
UNIT_TO_BASE = {"kmt": KMT_TO_T, "koz": KOZ_TO_OZ}

# segment EBITDA row, production row, realized price row, Pink Sheet column
SEGMENTS = [("al_ebitda", "al_production_kmt", "al_realized_usd_t", "aluminum"),
            ("phosphate_ebitda", "dap_production_kmt", "dap_realized_usd_t", "dap"),
            ("bmnm_ebitda", "gold_production_koz", "gold_realized_usd_oz", "gold")]
COMMODITIES = [s[3] for s in SEGMENTS]


def passthrough_values(a, key):
    return [float(v) for v in a.list(key)]


def model_years(a):
    return list(range(int(a.num("credit_first_year")), int(a.num("credit_last_year")) + 1))


def p3_volume_scale(a, years=None):
    """Phosphate 3 ramp as a (n_years, n_segments) volume multiplier: 1 except phosphate, which is
    1 + ramp share x capacity / FY25 DAP production. New tonnes earn the FY25 phosphate EBITDA per tonne at FY25
    prices and move with DAP at the same beta x revenue slope per tonne. Off by default (decisions 59)."""
    years = model_years(a) if years is None else years
    share = np.array([float(v) for v in a.list("p3_ramp_share")])
    if len(share) != len(years):
        raise ValueError(f"p3_ramp_share has {len(share)} values for {len(years)} model years")
    if share[np.array(years) < int(a.num("p3_first_production_year"))].any():
        raise ValueError("p3_ramp_share is non-zero before p3_first_production_year")
    cap_row = a.row("p3_capacity_kmt")
    base = a.row("dap_production_kmt", credit.FY)
    added = share * float(cap_row.value) * UNIT_TO_BASE[cap_row.unit] / (float(base.value) * UNIT_TO_BASE[base.unit])
    scale = np.ones((len(years), len(SEGMENTS)))
    scale[:, [s[3] for s in SEGMENTS].index("dap")] = 1 + added
    return scale


def ltm_anchor(a, px):
    """Start state for the H1-26 re-anchor: LTM segment EBITDA and corporate gap over ltm_hist_quarters, and the
    Pink Sheet average over the same months as the price that EBITDA corresponds to."""
    from src.inputs import period_months
    qs = a.list("ltm_hist_quarters")
    seg = np.array([sum(a.sar_m(s[0], q) for q in qs) for s in SEGMENTS])
    corp = sum(a.sar_m("corporate_ebitda", q) for q in qs)
    months = [m for q in qs for m in period_months(q)]
    p0 = np.array([float(px.loc[months, c].mean()) for c in COMMODITIES])
    return seg, corp, p0


def _chi2_sigma_ci(s, df, z):
    from scipy import stats
    tail = stats.norm.sf(z)
    return [float(s * np.sqrt(df / stats.chi2.ppf(1 - tail, df))), float(s * np.sqrt(df / stats.chi2.ppf(tail, df)))]


def _fisher_ci(r, n, z):
    h = z / np.sqrt(n - 3)
    return [float(np.tanh(np.arctanh(r) - h)), float(np.tanh(np.arctanh(r) + h))]


def calibration_estimates(a=None, price_df=None):
    """Monthly (base) and annual-scale sigma and correlation over the Tier 2 fit window, each with a 95% interval.
    Monthly: sigma = sd(monthly log return) x sqrt(12), chi-square interval on n - 1 returns; Fisher-z for correlation on n.
    Annual scale: overlapping k-month log changes (k = calib_annual_horizon_months). Overlapping changes are not
    independent, so the intervals use the number of non-overlapping k-month windows as the sample size (decisions 65).
    The calendar-year-average cross-check uses the full calendar years inside the window."""
    a = a or Assumptions()
    px = load_prices() if price_df is None else price_df
    window = px.loc[a.str("price_fit_start"):a.str("price_anchor_date"), COMMODITIES]
    z = a.num("credit_mc_ci_z")
    mpy, k = int(a.num("months_per_year")), int(a.num("calib_annual_horizon_months"))
    lp = np.log(window.values)
    r1 = np.diff(lp, axis=0)
    rk = lp[k:] - lp[:-k]
    n1, n_years = len(r1), len(r1) // k
    s1 = r1.std(axis=0, ddof=1) * np.sqrt(mpy)
    sk = rk.std(axis=0, ddof=1) * np.sqrt(mpy / k)
    c1, ck = np.corrcoef(r1, rowvar=False), np.corrcoef(rk, rowvar=False)
    years = window.index.year
    full = [y for y in sorted(set(years)) if (years == y).sum() == mpy]
    ann = window[np.isin(years, full)].groupby(window[np.isin(years, full)].index.year).mean()
    ca = np.corrcoef(np.diff(np.log(ann.values), axis=0), rowvar=False)
    pairs = [(0, 1), (0, 2), (1, 2)]
    name = lambda i, j: f"{COMMODITIES[i]}-{COMMODITIES[j]}"
    return {
        "window": [str(window.index[0].date()), str(window.index[-1].date())], "horizon_months": k,
        "n_monthly_returns": n1, "n_overlapping_changes": len(rk), "n_non_overlapping_years": n_years,
        "monthly": {"sigma": dict(zip(COMMODITIES, s1.tolist())),
                    "sigma_ci": {c: _chi2_sigma_ci(s1[i], n1 - 1, z) for i, c in enumerate(COMMODITIES)},
                    "corr": {name(i, j): float(c1[i, j]) for i, j in pairs},
                    "corr_ci": {name(i, j): _fisher_ci(c1[i, j], n1, z) for i, j in pairs}, "corr_matrix": c1.tolist()},
        "annual": {"sigma": dict(zip(COMMODITIES, sk.tolist())),
                   "sigma_ci": {c: _chi2_sigma_ci(sk[i], n_years - 1, z) for i, c in enumerate(COMMODITIES)},
                   "corr": {name(i, j): float(ck[i, j]) for i, j in pairs},
                   "corr_ci": {name(i, j): _fisher_ci(ck[i, j], n_years, z) for i, j in pairs}, "corr_matrix": ck.tolist()},
        "calendar_year_average_check": {"years": [int(full[0]), int(full[-1])], "n_changes": len(ann) - 1,
                                        "corr": {name(i, j): float(ca[i, j]) for i, j in pairs}},
    }


def capex_return(capex, a=None, n_years=None):
    """EBITDA added by new capex (sensitivity, decisions 66): capex spent in model year t earns capex_return_roic a year
    from year t + capex_return_lag_years. Constant capex c gives roic x c x max(0, t - lag + 1) in year t (0-based)."""
    a = a or Assumptions()
    n = n_years or len(model_years(a))
    lag = int(a.num("capex_return_lag_years"))
    return a.num("capex_return_roic") * capex * np.maximum(0, np.arange(n) - lag + 1).astype(float)


def load_model(a=None, price_df=None, beta=None, p0=None, ramp=False, anchor=None, calib=None, fit_start=None):
    """Price and segment inputs. sigma, correlation: monthly log returns from price_fit_start to the anchor.
    beta: pass-through, the share of a revenue move that reaches segment EBITDA. Scalar or one per segment.
    1.0 = costs fixed (the stress end). Default: credit_passthrough_legacy.
    p0: optional start prices (USD per unit, one per commodity) for the start-price sensitivity; segment EBITDA
    is moved by the same beta x revenue slope so the start state is consistent.
    ramp: True switches on the Phosphate 3 volume ramp (p3_* rows). Off reproduces every earlier number exactly.
    anchor: None (31-Dec-25 / FY25 base) or 'h1_26' (LTM to Q2-26 start, first step a half year; decisions 62).
    calib: None (monthly sigma and correlation, the base), 'annual' (both from 12-month changes), 'annual_corr' or
    'annual_vol' (one of the two; decisions 65).
    fit_start: None (price_fit_start) or another fit-window start date for the fit-window sensitivity (decisions 71)."""
    a = a or Assumptions()
    if beta is None:
        beta = a.num("credit_passthrough_legacy")
    px = load_prices() if price_df is None else price_df
    window = px.loc[fit_start or a.str("price_fit_start"):a.str("price_anchor_date"), COMMODITIES]
    dt = 1 / a.num("months_per_year")
    sigma = np.array([prices.fit_gbm(window[c].values, dt)[1] for c in COMMODITIES])
    corr = np.corrcoef(np.diff(np.log(window.values), axis=0), rowvar=False)
    if calib is not None:
        if calib not in ("annual", "annual_corr", "annual_vol"):
            raise ValueError(f"calib {calib!r}")
        est = calibration_estimates(a, px)["annual"]
        if calib in ("annual", "annual_vol"):
            sigma = np.array([est["sigma"][c] for c in COMMODITIES])
        if calib in ("annual", "annual_corr"):
            corr = np.array(est["corr_matrix"])
    fx = a.num("fx_sar_per_usd", "peg")
    fy_p0, rev, seg, q_fx = [], [], [], []
    for ebitda_key, q_key, realized_key, col in SEGMENTS:
        pink = mean_price(px, credit.FY, col)
        row = a.row(q_key, credit.FY)
        q = float(row.value) * UNIT_TO_BASE[row.unit]
        fy_p0.append(pink)
        seg.append(a.sar_m(ebitda_key, credit.FY))
        # SAR m of revenue per USD of Pink Sheet price: Q x FX x b x USD-to-USD-m
        rev.append(q * fx * (a.num(realized_key, credit.FY) / pink) * USD_TO_USD_M)
        q_fx.append(q * fx * USD_TO_USD_M)  # SAR m per USD of price with no basis: quantity for a hedge on the Pink Sheet price
    beta = np.broadcast_to(np.asarray(beta, dtype=float), (len(SEGMENTS),)).copy()
    rev, fy_p0, seg = np.array(rev), np.array(fy_p0), np.array(seg)
    sens = beta * rev
    corporate = a.sar_m("corporate_ebitda", credit.FY)
    step_dt = None
    if anchor == "h1_26":
        seg, corporate, fy_p0 = ltm_anchor(a, px)
        step_dt = credit.year_fractions(a)
    elif anchor is not None:
        raise ValueError(f"anchor {anchor!r}")
    start = fy_p0 if p0 is None else np.asarray(p0, dtype=float)
    seg = seg + sens * (start - fy_p0)
    return {"sigma": sigma, "corr": corr, "chol": np.linalg.cholesky(corr), "p0": start, "p0_fy25": fy_p0,
            "beta": beta, "calib": calib, "rev_sens": rev, "sens": sens, "q_fx": np.array(q_fx), "seg_ebitda": seg,
            "corporate": corporate, "vol_scale": p3_volume_scale(a) if ramp else None, "step_dt": step_dt,
            "n_paths": int(a.num("sim_n_paths")), "seed": int(a.num("sim_seed")), "n_obs": len(window) - 1,
            "z": a.num("credit_mc_ci_z"), "ebitda_pct": [float(q) for q in a.list("credit_mc_ebitda_percentiles")],
            "capex_grid": _grid(a, "credit_mc_capex_low", "credit_mc_capex_high", "credit_mc_capex_step"),
            "curve_x": _grid(a, "credit_mc_curve_x_low", "credit_mc_curve_x_high", "credit_mc_curve_x_step")}


def _grid(a, low, high, step):
    lo, hi, st = a.num(low), a.num(high), a.num(step)
    return lo + st * np.arange(int(round((hi - lo) / st)) + 1)


def correlate(Z, chol):
    """Z: (n_paths, n_years, n_factors) iid standard normal -> correlated shocks."""
    return Z @ chol.T


def simulate_prices(Z, model, sigma=None):
    """Annual zero-drift GBM from the FY25 Pink Sheet average. Returns (n_paths, n_years, n_commodities)."""
    sig = model["sigma"] if sigma is None else sigma
    shocks = correlate(Z, model["chol"])
    dt = model.get("step_dt")
    if dt is not None:  # uneven steps (H1-26 re-anchor): zero-drift exact GBM with step length dt[t] in years
        dt = np.asarray(dt, dtype=float)
        return np.stack([model["p0"][i] * np.exp(np.cumsum(-0.5 * sig[i] ** 2 * dt + sig[i] * np.sqrt(dt) * shocks[:, :, i], axis=1))
                         for i in range(len(COMMODITIES))], axis=2)
    return np.stack([prices.simulate_gbm(model["p0"][i], 0.0, sig[i], shocks[:, :, i], 1.0)[:, 1:]
                     for i in range(len(COMMODITIES))], axis=2)


def group_ebitda(P, model, seg_floor=None):
    """Segment EBITDA = FY25 + beta x revenue slope x (P - P0); group = sum - corporate gap. Not floored.
    beta = 1 is costs fixed: the whole revenue move reaches EBITDA. With the Phosphate 3 ramp on, each segment's
    EBITDA is scaled by its volume multiplier for the year (vol_scale; only phosphate differs from 1)."""
    seg = model["seg_ebitda"] + model["sens"] * (P - model["p0"])
    if model.get("vol_scale") is not None:
        seg = seg * model["vol_scale"]
    if seg_floor is not None:  # floor sensitivity only (decisions 71): a segment stops losing money, a curtailment proxy
        seg = np.maximum(seg, seg_floor)
    return seg.sum(axis=2) - model["corporate"]


def make_paths(inp, model, n_paths=None, seed=None, antithetic=True, sigma=None):
    """One set of pre-drawn shocks and the EBITDA paths they imply; reused for every capex level (CRN)."""
    n = model["n_paths"] if n_paths is None else n_paths
    Z = make_draws(n, len(inp["years"]), len(COMMODITIES), model["seed"] if seed is None else seed, antithetic)
    return Z, group_ebitda(simulate_prices(Z, model, sigma), model)


def make_draws_for(inp, model, n_paths=None, seed=None, antithetic=True):
    """The pre-drawn shocks make_paths would use, without building EBITDA (shared across beta for CRN)."""
    n = model["n_paths"] if n_paths is None else n_paths
    return make_draws(n, len(inp["years"]), len(COMMODITIES), model["seed"] if seed is None else seed, antithetic)


def leverage_paths(E, capex, inp, ebitda_add=None):
    """ebitda_add: optional function capex -> per-year EBITDA added (the new-capex EBITDA sensitivity)."""
    return credit.waterfall(E if ebitda_add is None else E + ebitda_add(capex), capex, inp)["L"]


def pair_ci(flags, z):
    """p_hat +/- z*s/sqrt(n/2), s the sample std of antithetic pair means (rows j and j + n/2)."""
    b = np.asarray(flags, dtype=float)
    half = len(b) // 2
    pairs = 0.5 * (b[:half] + b[half:])
    p, s = pairs.mean(), pairs.std(ddof=1)
    h = z * s / np.sqrt(half)
    return {"p": float(p), "se": float(s / np.sqrt(half)), "lo": float(max(p - h, 0.0)), "hi": float(min(p + h, 1.0)),
            "hits": int(b.sum()), "n": len(b)}


def pair_ci_mean(values, z):
    """Mean of a path value with a CI from antithetic pair means. Paths i and i + n/2 are the pairs."""
    half = len(values) // 2
    pairs = 0.5 * (values[:half] + values[half:])
    mean, se = float(pairs.mean()), float(pairs.std(ddof=1) / np.sqrt(half))
    return {"mean": mean, "se": se, "lo": mean - z * se, "hi": mean + z * se}


def pair_diff_ci(a, b, z):
    """Mean of a - b on common draws, CI from antithetic pair means of the difference. Not clipped."""
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    half = len(d) // 2
    pairs = 0.5 * (d[:half] + d[half:])
    se = float(pairs.std(ddof=1) / np.sqrt(half))
    return {"diff": float(pairs.mean()), "se": se, "lo": float(pairs.mean() - z * se), "hi": float(pairs.mean() + z * se)}


def iid_se(flags):
    """Standard error if the same flags were treated as independent draws."""
    p = np.mean(flags)
    return float(np.sqrt(p * (1 - p) / len(flags)))


def breach_row(L, x, z):
    return {"end_2030": pair_ci(L[:, -1] > x, z), "any_year": pair_ci((L > x).any(axis=1), z)}


def capex_table(E, inp, model):
    rows = []
    for capex in model["capex_grid"]:
        w = credit.waterfall(E, capex, inp)
        row = {"capex": float(capex), "funding_gap": pair_ci(credit.funding_gap(w["D"], inp)["gap"], model["z"])}
        for k, x in inp["thresholds"].items():
            row[k] = breach_row(w["L"], x, model["z"])
        rows.append(row)
    return rows


def breach_curve(E, inp, model):
    L = leverage_paths(E, inp["capex_guidance"], inp)
    return [{"x": float(x), **pair_ci((L > x).any(axis=1), model["z"])} for x in model["curve_x"]]


def headline(E, inp, model, breakevens, ebitda_add=None):
    """P at 2026 guidance capex and at the flat-EBITDA Tier 1 breakeven, for both thresholds."""
    out = []
    for k, x in inp["thresholds"].items():
        be = next(r["breakeven_capex"] for r in breakevens if r["scenario"] == "flat" and r["threshold"] == x)
        for label, capex in (("2026 guidance", inp["capex_guidance"]), ("Tier 1 breakeven", be)):
            out.append({"threshold": x, "capex_label": label, "capex": capex,
                        **breach_row(leverage_paths(E, capex, inp, ebitda_add), x, model["z"])})
    return out


def ebitda_pct_ci(E, model, a=None):
    """Pair-bootstrap percentile CIs for the EBITDA percentiles by year (F8): {pX: [[lo, hi] per year]}."""
    from src.ci_utils import pair_boot_percentiles_ci
    a = a or Assumptions()
    lo, hi = pair_boot_percentiles_ci(E, model["ebitda_pct"], int(a.num("on_tail_n_boot")), model["seed"], a.num("on_ci_tail"))
    return {f"p{q:g}": [[float(l), float(h)] for l, h in zip(lo[i], hi[i])] for i, q in enumerate(model["ebitda_pct"])}


def results(inp, breakevens, a=None, model=None):
    model = model or load_model(a)
    _, E = make_paths(inp, model)
    pct = np.percentile(E, model["ebitda_pct"], axis=0)
    return {
        "n_paths": model["n_paths"], "seed": model["seed"], "commodities": COMMODITIES,
        "sigma_annual": dict(zip(COMMODITIES, model["sigma"])), "correlation": model["corr"].tolist(),
        "n_monthly_returns": model["n_obs"], "p0_fy25_pink_sheet": dict(zip(COMMODITIES, model["p0"])),
        "sensitivity_sar_m_per_usd": dict(zip(COMMODITIES, model["sens"])),
        "one_year_ebitda_sd_first_order": dict(zip(COMMODITIES, model["sens"] * model["p0"] * model["sigma"])),
        "corporate_gap": model["corporate"],
        "ebitda_percentiles": {f"p{q:g}": v.tolist() for q, v in zip(model["ebitda_pct"], pct)},
        "ebitda_percentiles_ci": ebitda_pct_ci(E, model, a),
        "share_paths_ebitda_nonpositive": float((E <= 0).any(axis=1).mean()),
        "share_paths_ebitda_nonpositive_ci": pair_ci((E <= 0).any(axis=1), model["z"]),
        "capex_grid": capex_table(E, inp, model),
        "headline": headline(E, inp, model, breakevens),
        "funding_gap_at_guidance": pair_ci(
            credit.funding_gap(credit.waterfall(E, inp["capex_guidance"], inp)["D"], inp)["gap"], model["z"]),
        "funding_gap_at_zero_capex": pair_ci(credit.funding_gap(credit.waterfall(E, 0.0, inp)["D"], inp)["gap"], model["z"]),
        "breach_curve": {"label": "capex held at 2026 guidance (assumption)", "capex": inp["capex_guidance"],
                         "rows": breach_curve(E, inp, model)},
    }
