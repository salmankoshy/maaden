"""Heavy overnight items. Each writes results/overnight/<item>.json, tables and a figure. Never fetches data."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src import backtest, ci_utils, collar, corporate, credit, credit_mc, disruption, importance, options, ou, optimize, overnight_plots as op, policy_sim, rates, tail, vr_summary  # noqa: E402
from src.inputs import Assumptions, load_prices, period_months  # noqa: E402
from src.report_utils import load_items, out_root, save_item, set_out_dir_from_argv  # noqa: E402

set_out_dir_from_argv(sys.argv)
RES = out_root()
FIG = RES / "figures"
TAB = RES / "tables"
FIG.mkdir(parents=True, exist_ok=True)
BETA = None   # pass-through for the current pass; None = credit_passthrough_legacy (legacy keys, no suffix)
CALIB = None  # price calibration for the current pass: None = monthly (base); 'annual' = 12-month changes (decisions 65)
SUFFIX = ""   # appended to item names for non-legacy beta passes, e.g. "__beta0.50"


def save(name, data):
    save_item(name + SUFFIX, {**data, "passthrough_beta": BETA_USED, **({"calibration": CALIB} if CALIB else {})})


def ctx():
    a = Assumptions()
    inp, model = credit.load_inputs(a), credit_mc.load_model(a, beta=BETA, calib=CALIB)
    grid = credit_mc._grid(a, "on_capex_low", "on_capex_high", "on_capex_step")
    return a, inp, model, grid


def flat_row(r):
    """CSV-friendly row: nested CI dicts become key_field columns, [lo, hi] CI pairs become key_lo / key_hi."""
    out = {}
    for k, v in r.items():
        if isinstance(v, dict):
            out.update({f"{k}_{k2}": v2 for k2, v2 in v.items() if not isinstance(v2, (dict, list))})
        elif isinstance(v, (list, tuple)) and len(v) == 2 and "_ci" in k:
            out[f"{k}_lo"], out[f"{k}_hi"] = v
        else:
            out[k] = v
    return out


def table(rows, name):
    TAB.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(TAB / name, index=False, lineterminator="\n")


def q2_tail():
    a, inp, model, grid = ctx()
    _, E = credit_mc.make_paths(inp, model)
    xs = model["curve_x"]
    st = {"q": a.num("on_tail_q"), "cap": a.num("on_tail_cap_x"), "z": model["z"], "n_boot": int(a.num("on_tail_n_boot")),
          "seed": model["seed"], "x_stress": inp["thresholds"]["high"], "tol": a.num("on_tail_tol"), "xs": xs,
          "tail": a.num("on_ci_tail")}
    rows = [tail.capex_row(E, c, inp, st) for c in grid]
    closed = tail.reverse_stress_year1_closed_form(inp["ebitda"], inp, inp["thresholds"]["high"])
    save("q2_tail", {"x_grid": xs, "q": st["q"], "cap_x": st["cap"], "n_paths": model["n_paths"], "rows": rows,
                          "reverse_stress_zero_capex_closed_form": closed})
    table([flat_row({k: v for k, v in r.items() if k not in ("breach_curve", "breach_curve_ci")}) for r in rows], "q2_tail_metrics.csv")
    table([{"capex": r["capex"], **{f"x{x:.2f}": p for x, p in zip(xs, r["breach_curve"])}} for r in rows], "q2_breach_surface.csv")
    op.tail_figure(rows, xs, inp["capex_guidance"], FIG / "q2_tail.png", [float(v) for v in a.list("on_tail_figure_capex")])


def q3_corporate():
    a, inp, model, grid = ctx()
    _, E = credit_mc.make_paths(inp, model)
    quarters = a.list("on_corp_quarters")
    q = np.array([a.sar_m("corporate_ebitda", p) for p in quarters])
    n, T = E.shape
    gaps = corporate.annual_gaps(q, n, T, int(a.num("on_quarters_per_year")), np.random.default_rng([model["seed"], 3]))
    E_alt = corporate.replace_gap(E, model["corporate"], gaps)
    x, z = inp["thresholds"]["high"], model["z"]
    rows = []
    for c in grid:
        base = (credit.waterfall(E, c, inp)["L"] > x).any(axis=1)
        alt = (credit.waterfall(E_alt, c, inp)["L"] > x).any(axis=1)
        rows.append({"capex": float(c), "p_fixed": float(base.mean()), "p_resampled": float(alt.mean()),
                     "p_fixed_ci": credit_mc.pair_ci(base, z), "p_resampled_ci": credit_mc.pair_ci(alt, z),
                     **{f"diff_{k}": v for k, v in credit_mc.pair_diff_ci(alt, base, z).items()}})
    save("q3_corporate", {"quarters": quarters, "quarterly_gaps": q, "fixed_gap": model["corporate"],
                               "annual_mean_implied": q.mean() * a.num("on_quarters_per_year"),
                               "annual_gap_mean": gaps.mean(), "annual_gap_sd": gaps.std(), "threshold": x, "rows": rows})
    table([flat_row(r) for r in rows], "q3_corporate.csv")
    op.corporate_figure(rows, x, inp["capex_guidance"], FIG / "q3_corporate.png")


def q4_importance():
    a, inp, model, grid = ctx()
    pilot, n, z, seed = int(a.num("on_is_pilot_n")), int(a.num("on_is_n")), model["z"], model["seed"]
    x, alt = inp["thresholds"]["high"], a.num("on_is_x_alt")
    ce = (a.num("on_is_ce_rho"), a.num("on_is_ce_max_iter"))
    rows = [importance.compare(c, inp, model, x, pilot, n, seed, z, *ce) for c in grid if c <= a.num("on_is_capex_high")]
    conforming = importance.compare(0.0, inp, model, alt, pilot, n, seed, z, *ce)
    for r in rows + [conforming]:
        importance.diagnose(r, a.num("on_is_min_ess"), a.num("zero_hit_bound_k"), z)
    meets = [r["capex"] for r in rows if r["crude"]["hi"] < a.num("on_opt_limit")]
    save("q4_importance", {"rows_x3": rows, "conforming_case_x5_capex0": conforming,
                                "capex_points_with_crude_below_5pct_at_x3": meets})
    table([{"capex": r["capex"], "x": r["x"], "p_is": r["is"]["p"], "se_is": r["is"]["se"], "p_crude": r["crude"]["p"],
            "se_crude": r["crude"]["se"], "se_ratio": r["se_ratio_crude_over_is"],
            "effective_sample_size": r["is"]["effective_sample_size"]} for r in rows + [conforming]], "q4_importance.csv")
    op.importance_figure(rows, x, FIG / "q4_importance.png")


def q5_ou():
    a, inp, model, grid = ctx()
    px, cpi = load_prices(), ou.load_cpi()
    Z, E_gbm = credit_mc.make_paths(inp, model)
    x, z = inp["thresholds"]["high"], model["z"]
    window = px.loc[a.str("price_fit_start"):a.str("price_anchor_date"), credit_mc.COMMODITIES]
    real = ou.real_log_prices(window, cpi, credit.FY)
    specs, Es = {}, {}
    for spec in ("c", "hat"):
        f = ou.fit_model(a, px, cpi, spec)
        specs[spec] = f
        Es[spec] = credit_mc.group_ebitda(ou.simulate_prices(Z, model, f), model)
    boot = {c: ou.bootstrap_half_life(real[c].values, int(a.num("on_ou_n_boot")), np.random.default_rng(model["seed"]),
                                      a.num("on_ci_tail")) for c in credit_mc.COMMODITIES}
    rows = []
    for c in grid:
        base = (credit.waterfall(E_gbm, c, inp)["L"] > x).any(axis=1)
        row = {"capex": float(c), "p_gbm": credit_mc.pair_ci(base, z)}
        for spec in ("c", "hat"):
            flags = (credit.waterfall(Es[spec], c, inp)["L"] > x).any(axis=1)
            row[f"p_ou_{spec}"] = credit_mc.pair_ci(flags, z)
            row[f"diff_{spec}"] = credit_mc.pair_diff_ci(flags, base, z)
        rows.append(row)
    xs = model["curve_x"]
    curve, curve_ci = {}, {}
    for c in (float(v) for v in a.list("on_curve_capex_points")):
        ml = {"gbm": credit.waterfall(E_gbm, c, inp)["L"].max(axis=1)}
        ml.update({f"ou_{spec}": credit.waterfall(Es[spec], c, inp)["L"].max(axis=1) for spec in ("c", "hat")})
        curve[str(c)] = {k: [float((v > xv).mean()) for xv in xs] for k, v in ml.items()}
        curve_ci[str(c)] = {k: ci_utils.curve_ci(v, xs, z) for k, v in ml.items()}
    paths3 = (("gbm", E_gbm), ("ou_c", Es["c"]), ("ou_hat", Es["hat"]))
    pct = {k: np.percentile(E, model["ebitda_pct"], axis=0)[:, -1].tolist() for k, E in paths3}
    nb, tl = int(a.num("on_tail_n_boot")), a.num("on_ci_tail")
    pct_ci = {k: [list(v) for v in zip(*ci_utils.pair_boot_percentiles_ci(E[:, -1], model["ebitda_pct"], nb, model["seed"], tl))] for k, E in paths3}
    save("q5_ou", {"threshold": x, "fit": specs, "half_life_bootstrap_months_kendall": boot, "rows": rows, "x_grid": xs,
                        "breach_curves": curve, "breach_curves_ci": curve_ci, "ebitda_2030_p5_p50_p95": pct,
                        "ebitda_2030_p5_p50_p95_ci": pct_ci,
                        "cpi_note": "Oct-2025 log-interpolated; fit window ends Sep-2026 (last CPI)"})
    table([{"capex": r["capex"], "p_gbm": r["p_gbm"]["p"], "p_ou_kendall": r["p_ou_c"]["p"], "p_ou_raw_phi": r["p_ou_hat"]["p"],
            "diff_kendall": r["diff_c"]["diff"], "diff_kendall_lo": r["diff_c"]["lo"], "diff_kendall_hi": r["diff_c"]["hi"],
            "diff_raw": r["diff_hat"]["diff"], "diff_raw_lo": r["diff_hat"]["lo"], "diff_raw_hi": r["diff_hat"]["hi"]} for r in rows], "q5_ou_vs_gbm.csv")
    table([{"commodity": c, **{k: specs["c"]["params"][c][k] for k in ("n", "phi_hat", "phi_c", "adf_p_value", "theta_hat", "kappa", "sigma", "half_life_months")},
            "half_life_raw_phi": ou.half_life(specs["c"]["params"][c]["phi_hat"]), **boot[c]} for c in credit_mc.COMMODITIES], "q5_ou_fit.csv")
    op.ou_figure(rows, xs, curve, inp["capex_guidance"], x, FIG / "q5_ou_vs_gbm.png")


def q6_backtest():
    a, inp, model, _ = ctx()
    px, cpi = load_prices(), ou.load_cpi()
    window, h = int(a.num("on_bt_window_months")), int(a.num("on_bt_horizon"))
    low, high, zc = a.num("on_bt_low"), a.num("on_bt_high"), model["z"]
    z = np.random.default_rng([model["seed"], 6]).standard_normal(int(a.num("on_bt_n_sims")))
    data = px.loc[a.str("on_bt_start"):, credit_mc.COMMODITIES].dropna()
    real = ou.real_log_prices(data, cpi, credit.FY)
    data = data.loc[real.index]
    recent = np.datetime64(a.str("on_bt_recent_start"))
    rows, overall = [], {}
    for c in credit_mc.COMMODITIES:
        origins, hits = backtest.rolling(data[c].values, real[c].values, window, h, z, low, high)
        dates = data.index.values[origins]
        full = backtest.coverage_summary(hits, zc, h - 1)
        sub = backtest.coverage_summary({k: v[dates >= recent] for k, v in hits.items()}, zc, h - 1)
        overall[c] = {"first_origin": str(dates[0])[:10], "last_origin": str(dates[-1])[:10], "full": full, "since_2010": sub}
        for sample, res in (("full", full), ("since_2010", sub)):
            for m, r in res.items():
                rows.append({"commodity": c, "sample": sample, "model": m, **r})
    fit_end, stress_end = a.str("on_bt_stress_fit_end"), a.str("on_bt_stress_end")
    fans = {}
    idx_fit = data.index.get_loc(np.datetime64(fit_end))
    fut = data.loc[fit_end:stress_end].iloc[1:]
    base_cpi = ou.fill_cpi_gaps(cpi)
    defl = (base_cpi.reindex(fut.index) / base_cpi.loc[period_months(credit.FY)].mean()).values
    for c in credit_mc.COMMODITIES:
        f = backtest.fan(data[c].values[idx_fit - window:idx_fit + 1], real[c].values[idx_fit - window:idx_fit + 1], defl, len(fut), z, low, high)
        act = fut[c].values
        inside = lambda lo, hi: ((act >= np.array(lo)) & (act <= np.array(hi))).astype(float)
        fans[c] = {**f, "actual": act.tolist(), "dates": [str(d)[:7] for d in fut.index.values]}
        for m in ("gbm", "ou"):
            v = inside(f[f"{m}_lo"], f[f"{m}_hi"])
            se = backtest.newey_west_se(v, h - 1)  # consecutive months of one fan are autocorrelated (F8)
            fans[c][f"share_months_inside_{m}"] = float(v.mean())
            fans[c][f"share_months_inside_{m}_ci"] = [float(max(v.mean() - zc * se, 0.0)), float(min(v.mean() + zc * se, 1.0))]
            fans[c][f"share_months_inside_{m}_count"] = [int(v.sum()), len(v)]
    save("q6_backtest", {"target_coverage": high - low, "window_months": window, "horizon_months": h, "rolling": overall,
                              "fit_on_pre_2020": fans, "newey_west_lags": h - 1})
    table(rows, "q6_coverage.csv")
    op.backtest_figures(overall, fans, high - low, FIG / "q6_coverage.png", FIG / "q6_2020_22.png")


def q7_collar():
    a, inp, model, grid = ctx()
    px, cpi = load_prices(), ou.load_cpi()
    spot = float(px.loc[a.str("price_anchor_date"), "aluminum"])
    st = collar.strikes(a, inp, model, spot)
    ratios = [float(v) for v in a.list("on_collar_ratios")]
    x, z = inp["thresholds"]["high"], model["z"]
    Z, _ = credit_mc.make_paths(inp, model)
    out = {"strikes_at_spot": st, "ratios": ratios, "threshold": x, "n_paths": model["n_paths"],
           "analytic_leg_full_production_per_year": collar.analytic_leg(model, st["floor_ratio"], st["sigma"], st["T"]),
           "measure_note": "Priced under Q (futures martingale); breaches simulated under P. Under zero-drift GBM P and Q coincide for the futures, so expected P&L is zero by construction. OU-P shows a case where they differ."}
    worlds = {"gbm": credit_mc.simulate_prices(Z, model), "ou_raw": ou.simulate_prices(Z, model, ou.fit_model(a, px, cpi, "hat"))}
    for name, P in worlds.items():
        E = credit_mc.group_ebitda(P, model)
        cash = collar.hedge_cash(P, model, st["floor_ratio"], st["call_ratio"], 1.0)
        put, call = collar.legs(P, model, st["floor_ratio"], st["call_ratio"])
        out[name] = {"rows": collar.evaluate(E, cash, ratios, grid, inp, x, z), "pnl": collar.pnl_summary(cash, put, call, ratios, z)}
    save("q7_collar", out)
    table(out["gbm"]["rows"], "q7_collar_gbm.csv")
    table(out["ou_raw"]["rows"], "q7_collar_ou.csv")
    op.collar_figure(out, inp["capex_guidance"], "European collar", "q7", FIG / "q7_collar.png")


def q8_asian():
    a, inp, model, grid = ctx()
    px = load_prices()
    spot = float(px.loc[a.str("price_anchor_date"), "aluminum"])
    i = credit_mc.COMMODITIES.index("aluminum")
    sigma, r, T = float(model["sigma"][i]), inp["r"], a.num("on_collar_tenor_years")
    floor, m = a.num("on_collar_floor"), int(a.num("on_asian_months"))
    euro = collar.strikes(a, inp, model, spot)
    rng = np.random.default_rng([model["seed"], 8])
    z_strike = rng.standard_normal((int(a.num("on_asian_strike_n")), m))
    k_c = options.asian_zero_cost_call_strike(spot, floor, sigma, T, r, z_strike)
    z_price = rng.standard_normal((int(a.num("on_asian_price_n")), m))
    put = options.asian_mc(spot, floor * spot, sigma, T, r, "put", z_price)
    call = options.asian_mc(spot, k_c, sigma, T, r, "call", z_price)
    bounds = {"euro_put_same_strike": options.black76(spot, floor * spot, sigma, T, r, "put"),
              "euro_call_same_strike": options.black76(spot, k_c, sigma, T, r, "call"), "geo_put": put["geo_closed"], "geo_call": call["geo_closed"]}
    ratio_c = k_c / spot
    ratios = [float(v) for v in a.list("on_collar_ratios")]
    x, zc = inp["thresholds"]["high"], model["z"]
    Z, _ = credit_mc.make_paths(inp, model)
    P = credit_mc.simulate_prices(Z, model)
    E = credit_mc.group_ebitda(P, model)
    F, al = collar.forwards(P, model)
    n, Ty = al.shape
    bridge_z = np.random.default_rng([model["seed"], 81]).standard_normal((n // 2, Ty, m - 1))
    bridge_z = np.concatenate([bridge_z, -bridge_z])
    A = np.stack([options.bridge_monthly(F[:, t], al[:, t], sigma, m, bridge_z[:, t, :]).mean(axis=1) for t in range(Ty)], axis=1)
    cash_a = model["q_fx"][i] * options.collar_payoff(A, F, floor, ratio_c)
    cash_e = collar.hedge_cash(P, model, euro["floor_ratio"], euro["call_ratio"], 1.0)
    rows = collar.evaluate(E, cash_a, ratios, grid, inp, x, zc)
    for row in rows:
        f_a = (credit.waterfall(E + row["ratio"] * cash_a, row["capex"], inp)["L"] > x).any(axis=1)
        f_e = (credit.waterfall(E + row["ratio"] * cash_e, row["capex"], inp)["L"] > x).any(axis=1)
        row.update({f"vs_euro_{k}": v for k, v in credit_mc.pair_diff_ci(f_a, f_e, zc).items()})
    pnl = collar.pnl_summary(cash_a, model["q_fx"][i] * np.maximum(floor * F - A, 0), model["q_fx"][i] * np.maximum(A - ratio_c * F, 0), ratios, zc)
    save("q8_asian", {"spot": spot, "sigma": sigma, "r": r, "months": m, "K_put": floor * spot, "K_call": k_c, "call_ratio": ratio_c,
                           "euro_call_ratio": euro["call_ratio"], "put": put, "call": call, "bounds": bounds,
                           "premium_gap": call["cv"] - put["cv"], "premium_gap_se": float(np.hypot(call["cv_se"], put["cv_se"])),
                           "cv_se_ratio_put": put["plain_se"] / put["cv_se"], "cv_se_ratio_call": call["plain_se"] / call["cv_se"],
                           "rows": rows, "pnl": pnl, "threshold": x})
    table(rows, "q8_asian.csv")
    op.collar_figure({"gbm": {"rows": rows, "pnl": pnl}, "ratios": ratios, "threshold": x}, inp["capex_guidance"], "Asian collar", "q8", FIG / "q8_asian.png")


def policy_grid(a, inp):
    return credit_mc._grid(a, "on_capex_low", "on_capex_high", "on_policy_capex_step")


def q9_deferral():
    a, inp, model, _ = ctx()
    grid = policy_grid(a, inp)
    x, z = inp["thresholds"]["high"], model["z"]
    _, E = credit_mc.make_paths(inp, model)
    lag = int(a.num("on_defer_lag_years"))
    rows = []
    for c in grid:
        base = policy_sim.breach(policy_sim.simulate(E, c, inp), x)
        for tr in a.list("on_defer_triggers"):
            for f in a.list("on_defer_fractions"):
                for roic in a.list("on_defer_roics"):
                    sim = policy_sim.simulate(E, c, inp, trigger=float(tr), defer=float(f), roic=float(roic), lag=lag)
                    flags = policy_sim.breach(sim, x)
                    forgone = sim["ebitda_forgone"].mean(axis=1)
                    rows.append({"capex": float(c), "trigger": float(tr), "defer": float(f), "roic": float(roic), "p": float(flags.mean()),
                                 "base_p": float(base.mean()), **credit_mc.pair_diff_ci(flags, base, z),
                                 "p_ci": credit_mc.pair_ci(flags, z), "base_p_ci": credit_mc.pair_ci(base, z),
                                 "ebitda_forgone_per_year": credit_mc.pair_ci_mean(forgone, z),
                                 "mean_backlog_2030": float(sim["backlog"][:, -1].mean()),
                                 "mean_backlog_2030_ci": credit_mc.pair_ci_mean(sim["backlog"][:, -1], z),
                                 "share_paths_backlog_2030": float((sim["backlog"][:, -1] > 0).mean()),
                                 "share_paths_backlog_2030_ci": credit_mc.pair_ci(sim["backlog"][:, -1] > 0, z)})
    save("q9_deferral", {"threshold": x, "lag_years": lag, "rows": rows,
                              "caveat": "Backlog unspent at 2030 flatters 2030 debt; the mean is reported per row."})
    table([flat_row({k: (v["mean"] if isinstance(v, dict) and not k.endswith("_ci") else v) for k, v in r.items()}) for r in rows], "q9_deferral.csv")
    op.deferral_figure(rows, inp["capex_guidance"], x, FIG / "q9_deferral.png")


def q10_disruption():
    a, inp, model, _ = ctx()
    grid = policy_grid(a, inp)
    x, z = inp["thresholds"]["high"], model["z"]
    Z, E = credit_mc.make_paths(inp, model)
    P = credit_mc.simulate_prices(Z, model)
    T, mpy = len(inp["years"]), a.num("months_per_year")
    drawn = disruption.predraw(len(P), int(a.num("on_dis_max_events")), np.random.default_rng([model["seed"], 10]))
    base = {float(c): (credit.waterfall(E, c, inp)["L"] > x).any(axis=1) for c in grid}
    rows, counts = [], []
    for lam in (float(v) for v in a.list("on_dis_lambdas")):
        means = [float(v) for v in a.list("on_dis_means")] if lam > 0 else [float(a.list("on_dis_means")[0])]
        hairs = [float(v) for v in a.list("on_dis_haircuts")] if lam > 0 else [float(a.list("on_dis_haircuts")[0])]
        laws = a.list("on_dis_laws") if lam > 0 else [a.list("on_dis_laws")[0]]
        if lam > 0:
            n = disruption.event_count(disruption.arrival_years(drawn["aluminum"]["gaps"], lam), T)
            counts.append({"lambda": lam, "mean_events": float(n.mean()), "se": float(n.std(ddof=1) / np.sqrt(len(n))), "lambda_T": lam * T})
        for m in means:
            for law in laws:
                for h in hairs:
                    lost = disruption.lost_ebitda(P, model, drawn, lam, m, law, h, T, mpy)
                    lost_ci = credit_mc.pair_ci_mean(lost.mean(axis=1), z)  # outage draws are per path; pair means are still iid units
                    for c in grid:
                        flags = (credit.waterfall(E - lost, c, inp)["L"] > x).any(axis=1)
                        rows.append({"capex": float(c), "lambda": lam, "mean_months": m, "law": law, "haircut": h, "p": float(flags.mean()),
                                     **credit_mc.pair_diff_ci(flags, base[float(c)], z), "lost_per_year": float(lost.mean()),
                                     "p_ci": credit_mc.pair_ci(flags, z), "lost_per_year_ci": lost_ci})
    lam_h, hist = a.num("on_dis_lambda_history"), []
    law_h = a.list("on_dis_laws")[0]
    for m in (float(v) for v in a.list("on_dis_means")):
        for h in (float(v) for v in a.list("on_dis_haircuts")):
            lost = disruption.lost_ebitda(P, model, drawn, lam_h, m, law_h, h, T, mpy)
            for c in grid:
                flags = (credit.waterfall(E - lost, c, inp)["L"] > x).any(axis=1)
                hist.append({"capex": float(c), "lambda": lam_h, "mean_months": m, "law": law_h, "haircut": h, "p": float(flags.mean()),
                             **credit_mc.pair_diff_ci(flags, base[float(c)], z), "lost_per_year": float(lost.mean()),
                             "p_ci": credit_mc.pair_ci(flags, z), "lost_per_year_ci": credit_mc.pair_ci_mean(lost.mean(axis=1), z)})
    save("q10_disruption", {"threshold": x, "rows": rows, "event_counts": counts, "lambda_history": lam_h, "history_rows": hist,
                            "history_note": "Outage rate the cited history supports (on_dis_lambda_history: 3 events in 45 years). The grid rows are stress scenarios.", "citations": "inputs/disruption_events.csv (Tanker War 1981-88, Red Sea 2023-25, Hormuz 2026); events justify ranges, not a fitted frequency",
                                 "basis": "Revenue lost at realized price, costs fixed. Grid is scenario, not a calibrated frequency."})
    table([flat_row(r) for r in rows], "q10_disruption.csv")
    op.disruption_figure(rows, inp["capex_guidance"], x, FIG / "q10_disruption.png")


def rate_world(a, inp, model, n_paths, seed):
    """SOFR-fitted Vasicek annual average rates, antithetic in the pair layout of make_paths, independent of prices."""
    pct = a.num("on_vas_percent_units")
    start, end = a.str("on_vas_start_date"), a.str("on_vas_end_date")
    sofr = rates.load_monthly("sofr_daily.csv", pct).loc[start:end]
    mpy, T = int(a.num("months_per_year")), len(inp["years"])
    dt = 1 / mpy
    fit = rates.fit_vasicek(sofr.values, dt)
    x0 = float(sofr.loc[a.str("on_vas_start_month")])
    half = n_paths // 2
    z = np.random.default_rng(seed).standard_normal((half, T * mpy))
    monthly = rates.simulate_monthly(x0, fit["kappa"], fit["theta"], fit["sigma"], np.concatenate([z, -z]), dt)
    K = rates.par_swap_rate(x0, fit["kappa"], fit["theta"], fit["sigma"], int(a.num("on_vas_swap_tenor")))
    return {"fit": fit, "x0": x0, "K": K, "s0": rates.base_reference(sofr, credit.FY), "s_annual": rates.annual_average(monthly, mpy),
            "floating": 1 - a.num("fixed_rate_share", "31-Dec-25"), "share_below_zero": float((monthly < 0).any(axis=1).mean())}


def q11_rates():
    a, inp, model, _ = ctx()
    grid = policy_grid(a, inp)
    x, z = inp["thresholds"]["high"], model["z"]
    _, E = credit_mc.make_paths(inp, model)
    w = rate_world(a, inp, model, len(E), [model["seed"], 11])
    shares = [float(v) for v in a.list("on_vas_swap_shares")]
    pct = a.num("on_vas_percent_units")
    start, end = a.str("on_vas_start_date"), a.str("on_vas_end_date")
    dff_fit = rates.fit_vasicek(rates.load_monthly("dff_daily.csv", pct).loc[start:end].values, 1 / a.num("months_per_year"))
    paths = {h: rates.effective_rate(w["s_annual"], inp["r"], w["floating"], w["s0"], h, w["K"]) for h in shares}
    rows = []
    for c in grid:
        fixed = policy_sim.simulate(E, c, inp)
        base_flags = policy_sim.breach(fixed, x)
        float_sim = policy_sim.simulate(E, c, inp, rate=paths[0.0])
        float_flags = policy_sim.breach(float_sim, x)
        for h in shares:
            sim = policy_sim.simulate(E, c, inp, rate=paths[h])
            flags = policy_sim.breach(sim, x)
            extra = (sim["interest"] - float_sim["interest"]).mean(axis=1)
            rows.append({"capex": float(c), "swap_share": h, "p": float(flags.mean()), "p_constant_rate": float(base_flags.mean()),
                         "p_ci": credit_mc.pair_ci(flags, z), "p_constant_rate_ci": credit_mc.pair_ci(base_flags, z),
                         "vs_constant": credit_mc.pair_diff_ci(flags, base_flags, z), "vs_unswapped": credit_mc.pair_diff_ci(flags, float_flags, z),
                         "extra_interest_per_year": credit_mc.pair_ci_mean(extra, z)})
    dc = credit.debt_currency(a)
    save("q11_rates", {"threshold": x, "sofr_fit": w["fit"], "dff_fit_same_window": dff_fit, "x0": w["x0"], "s0_fy25": w["s0"], "floating_share": w["floating"],
                            "swap_rate_5y": w["K"], "share_paths_negative_rate": w["share_below_zero"], "rows": rows,
                            "debt_currency": dc,
                            "proxy_flag": f"Floating debt is about {100 * dc['sar_share_floating']:.0f}% SAR (SAIBOR) and {100 * dc['usd_share_floating']:.0f}% USD (SOFR) by Note 35.11 drawdowns (sukuk and SIDF fixed, Note 46.1.2); the whole floating share is driven by SOFR. The SAR peg ties SAMA policy rates to the Fed, so the common factor is captured; the SAIBOR-SOFR spread is not modeled (no public SAIBOR history in the repo).",
                            "history": f"SOFR {start} to {end}, above 5 years, so DFF is a comparison and not a replacement."})
    table([{"capex": r["capex"], "swap_share": r["swap_share"], "p": r["p"], "p_constant_rate": r["p_constant_rate"], "vs_constant": r["vs_constant"]["diff"],
            "vs_constant_lo": r["vs_constant"]["lo"], "vs_constant_hi": r["vs_constant"]["hi"], "vs_unswapped": r["vs_unswapped"]["diff"], "vs_unswapped_lo": r["vs_unswapped"]["lo"],
            "vs_unswapped_hi": r["vs_unswapped"]["hi"], "extra_interest": r["extra_interest_per_year"]["mean"], "extra_interest_lo": r["extra_interest_per_year"]["lo"],
            "extra_interest_hi": r["extra_interest_per_year"]["hi"], "p_lo": r["p_ci"]["lo"], "p_hi": r["p_ci"]["hi"],
            "p_constant_rate_lo": r["p_constant_rate_ci"]["lo"], "p_constant_rate_hi": r["p_constant_rate_ci"]["hi"]} for r in rows], "q11_rates.csv")
    op.rates_figure(rows, inp["capex_guidance"], x, FIG / "q11_rates.png")


def guidance_selection(a, w, cfgs, inp, roic, lag, x, zc, alpha, pts, delta_pts, fy25):
    """Subset selection and KN on P(max L > x) at the guidance capex, where the policies differ (decisions 67). Antithetic pair
    means are averaged in batches so the inputs are close to normal; configurations with identical breach flags on every path
    are merged before selection. The indifference zone is delta_pts points, and its capex equivalent is the no-policy breach
    slope at guidance, from a paired difference one Tier 2 grid step up."""
    c = inp["capex_guidance"]
    batch, n0, step = int(a.num("on_opt_sel_batch_pairs")), int(a.num("on_opt_sel_n0_batches")), int(a.num("on_opt_sel_step_batches"))
    flags = [policy_sim.breach(optimize.run(w, cfg, c, inp, roic, lag), x) for cfg in cfgs]
    groups = optimize.distinct(flags)
    Y = np.column_stack([optimize.batch_means(optimize.pair_means(flags[g[0]].astype(float)), batch) for g in groups]) * pts
    ss = optimize.subset(Y, alpha, n0, step, len(Y))
    kn = optimize.kn(Y, alpha, delta_pts, n0)
    rows = []
    for i, cfg in enumerate(cfgs):
        cost, _ = optimize.path_cost(w, cfg, c, inp, roic, lag)
        rows.append({"config_id": i, "config": optimize.label(cfg), "p": credit_mc.pair_ci(flags[i], zc),
                     "cost_sar_m_per_year": credit_mc.pair_ci_mean(cost, zc),
                     "diff_vs_no_policy": credit_mc.pair_diff_ci(flags[i], flags[0], zc)})
    cstep = a.num("credit_mc_capex_step")
    up = policy_sim.breach(optimize.run(w, cfgs[0], c + cstep, inp, roic, lag), x)
    slope = credit_mc.pair_diff_ci(up, flags[0], zc)
    per_bn = slope["diff"] * pts / (cstep / 1000.0)
    ids = lambda idx: [groups[j][0] for j in idx]
    return {"capex": c, "batch_pairs": batch, "n_batches": len(Y), "n0_batches": n0, "delta_pts": delta_pts, "alpha": alpha,
            "groups": groups, "rows": rows,
            "subset_survivors": ids(ss["survivors"]), "subset_reps": ss["reps_used"],
            "kn_survivors": ids(kn["survivors"]), "kn_best": groups[kn["best"]][0], "kn_best_config": optimize.label(cfgs[groups[kn["best"]][0]]),
            "kn_reps": kn["reps_used"],
            "delta_justification": {"no_policy_slope_pts_per_sar_bn": per_bn, "slope_step_sar_m": cstep, "slope_diff_ci": slope,
                                    "delta_in_capex_sar_m": delta_pts / per_bn * 1000.0 if per_bn > 0 else None}}


def q12_optimize():
    a, inp, model, _ = ctx()
    grid = policy_grid(a, inp)
    x, zc, spec = inp["thresholds"]["high"], model["z"], a
    n = int(a.num("on_opt_n_paths"))
    roic, lag = a.num("on_opt_roic"), int(a.num("on_defer_lag_years"))
    alpha, pts = a.num("on_opt_alpha"), a.num("on_opt_points_per_unit")
    delta_pts = a.num("on_opt_delta_pts")
    fy25 = inp["ebitda"]
    swaps = [float(v) for v in a.list("on_opt_swaps")]
    rules = [(None if t == "none" else float(t), float(f)) for t, f in zip(a.list("on_opt_triggers"), a.list("on_opt_fractions"))]
    cfgs = optimize.configs([float(v) for v in a.list("on_opt_hedges")], rules, swaps)
    st = collar.strikes(a, inp, model, model["p0"][credit_mc.COMMODITIES.index("aluminum")])
    px, cpi = load_prices(), ou.load_cpi()
    ou_fit = ou.fit_model(a, px, cpi, "hat")

    def build(n_paths, seed, model_name="gbm"):
        Z, E = credit_mc.make_paths(inp, model, n_paths=n_paths, seed=seed)
        P = credit_mc.simulate_prices(Z, model)
        if model_name == "ou":
            P = ou.simulate_prices(Z, model, ou_fit)
            E = credit_mc.group_ebitda(P, model)
        rw = rate_world(a, inp, model, n_paths, [seed, 12])
        return optimize.world(E, P, rw["s_annual"], model, st["floor_ratio"], st["call_ratio"], inp, rw["floating"], rw["s0"], rw["K"], swaps)

    main_seed, fresh_seed, double_seed = model["seed"] + 1000, model["seed"] + 2000, model["seed"] + 3000
    w = build(n, main_seed)
    limits = [float(v) for v in a.list("on_opt_limits_sensitivity")]
    selection = []
    for c in grid:
        cis = [credit_mc.pair_ci(policy_sim.breach(optimize.run(w, cfg, c, inp, roic, lag), x), zc) for cfg in cfgs]
        ps, ucb = np.array([v["p"] for v in cis]), np.array([v["hi"] for v in cis])
        flags = np.column_stack([optimize.pair_means(policy_sim.breach(optimize.run(w, cfg, c, inp, roic, lag), x).astype(float)) for cfg in cfgs])
        costs, parts = zip(*[optimize.path_cost(w, cfg, c, inp, roic, lag) for cfg in cfgs])
        Y = np.column_stack([optimize.pair_means(v) for v in costs]) * pts / fy25
        kn_breach = optimize.kn(flags * pts, alpha, delta_pts, int(a.num("on_opt_kn_n0_breach")))
        y_se = Y.std(axis=0, ddof=1) / np.sqrt(len(Y))  # Y rows are antithetic pair means
        row = {"capex": float(c), "p": ps.tolist(), "ucb": ucb.tolist(), "lcb": [v["lo"] for v in cis],
               "cost_pct_fy25_ebitda": Y.mean(axis=0).tolist(),
               "cost_pct_fy25_ebitda_ci": [[float(m - zc * s), float(m + zc * s)] for m, s in zip(Y.mean(axis=0), y_se)],
               "lowest_breach_kn": {**kn_breach, "config": optimize.label(cfgs[kn_breach["best"]]), "p": float(ps[kn_breach["best"]])}, "by_limit": {}}
        for lim in limits:
            feas = np.flatnonzero(ucb <= lim)
            if not len(feas):
                row["by_limit"][str(lim)] = {"feasible": [], "note": "no config meets the limit"}
                continue
            sub = Y[:, feas]
            ss = optimize.subset(sub, alpha, int(a.num("on_opt_subset_n0")), int(a.num("on_opt_subset_step")), int(a.num("on_opt_subset_max")))
            k_c = optimize.kn(sub, alpha, delta_pts, int(a.num("on_opt_kn_n0_cost")))
            best = int(feas[k_c["best"]])
            row["by_limit"][str(lim)] = {"feasible": feas.tolist(), "subset_survivors": feas[ss["survivors"]].tolist(), "subset_reps": ss["reps_used"],
                                         "kn_survivors": feas[k_c["survivors"]].tolist(), "kn_reps": k_c["reps_used"], "kn_best": best, "kn_best_config": optimize.label(cfgs[best]),
                                         "kn_best_p": float(ps[best]), "kn_best_cost_pct": float(Y[:, best].mean())}
        selection.append(row)
    sel_guid = guidance_selection(a, w, cfgs, inp, roic, lag, x, zc, alpha, pts, delta_pts, fy25)
    fresh, doubled = build(n, fresh_seed), build(2 * n, double_seed)
    tol, lo, hi = a.num("on_opt_tol"), a.num("on_capex_low"), a.num("on_capex_high")
    worlds = {"gbm": w, "ou": build(n, main_seed, "ou")}
    front = []
    for i, cfg in enumerate(cfgs):
        row = {"config_id": i, "config": optimize.label(cfg), **{k: cfg[k] for k in ("hedge", "trigger", "defer", "swap")}}
        for name, wd in worlds.items():
            for lim in limits:
                row[f"{name}_{lim}"] = optimize.frontier(lambda c: optimize.breach_ucb(wd, cfg, c, inp, roic, lag, x, zc), lo, hi, lim, tol)
                if name == "gbm":  # F8: sampling range of s*, from the point estimate and the LCB on the same draws
                    row[f"{name}_{lim}_range"] = {
                        "ucb": row[f"{name}_{lim}"],
                        "point": optimize.frontier(lambda c: optimize.breach_p(wd, cfg, c, inp, roic, lag, x), lo, hi, lim, tol),
                        "lcb": optimize.frontier(lambda c: optimize.breach_lcb(wd, cfg, c, inp, roic, lag, x, zc), lo, hi, lim, tol)}
        star = row["gbm_" + str(a.num("on_opt_limit"))]
        if star is None:
            row["validation"] = None
        else:
            flags = policy_sim.breach(optimize.run(fresh, cfg, star, inp, roic, lag), x)
            star2 = optimize.frontier(lambda c: optimize.breach_ucb(doubled, cfg, c, inp, roic, lag, x, zc), lo, hi, a.num("on_opt_limit"), tol)
            row["validation"] = {"fresh_stream": credit_mc.pair_ci(flags, zc), "s_star_at_2n": star2, "n": n}
        front.append(row)
    p0_rows = [{"config": optimize.label(cfg), **credit_mc.pair_ci(policy_sim.breach(optimize.run(fresh, cfg, lo, inp, roic, lag), x), zc)} for cfg in cfgs]
    edge = []
    del fresh, doubled, worlds
    for run in range(int(a.num("on_opt_edge_runs")) if not SUFFIX else 0):  # 1M-path check at the legacy beta only
        seed = model["seed"] + 4000 + run
        _, E = credit_mc.make_paths(inp, model, n_paths=int(a.num("on_opt_edge_n_paths")), seed=seed)
        rw = rate_world(a, inp, model, len(E), [seed, 12])
        rate = rates.effective_rate(rw["s_annual"], inp["r"], rw["floating"], rw["s0"], 0.0, rw["K"])
        edge.append({"seed": seed, "n": len(E), "constant_rate": credit_mc.pair_ci((credit.waterfall(E, lo, inp)["L"] > x).any(axis=1), zc),
                     "vasicek": credit_mc.pair_ci(policy_sim.breach(policy_sim.simulate(E, lo, inp, rate=rate), x), zc)})
        del E, rw, rate
    attribution = {}
    for i, name in enumerate(["none"] + list(credit_mc.COMMODITIES)):
        sig = model["sigma"].copy()
        if name != "none":
            sig[i - 1] = 0.0
        _, E = credit_mc.make_paths(inp, model, n_paths=n, seed=main_seed, sigma=sig)
        attribution["all_volatile" if name == "none" else f"{name}_sigma_zero"] = credit_mc.pair_ci((credit.waterfall(E, lo, inp)["L"] > x).any(axis=1), zc)
    save("q12_optimize", {"rule": "s* = max capex with UCB95[p_hat(s)] <= p_max (plan section 4); feasibility in selection uses the same UCB",
                               "zero_capex_no_policy_large_sample": edge, "zero_capex_breach_by_volatility_source": attribution, "threshold": x, "limit": a.num("on_opt_limit"), "limits_shown": limits, "alpha": alpha, "delta_pts": delta_pts, "n_paths": n, "roic": roic,
                               "configs": [{**c, "label": optimize.label(c)} for c in cfgs], "selection": selection, "frontier": front,
                               "selection_note": "selection (by capex) ranks UCB-feasible configs on cost. At low capex deferral configs coincide and hedges are free under zero drift, so it does not rank policies; use selection_guidance (decisions 67).",
                               "selection_guidance": sel_guid, "breach_at_zero_capex_fresh": p0_rows,
                               "formula_source": "Kim and Nelson (2001) standard formulas; not checked against L15, which is not in the repo.",
                               "cost_note": "Hedge cost under zero-drift P is zero by construction, so hedging looks free apart from noise. No fees, margin or credit charge."})
    table([flat_row({k: v for k, v in r.items() if k != "validation"}) | ({"fresh_p": r["validation"]["fresh_stream"]["p"], "fresh_lo": r["validation"]["fresh_stream"]["lo"], "fresh_hi": r["validation"]["fresh_stream"]["hi"], "s_star_2n": r["validation"]["s_star_at_2n"]} if r["validation"] else {}) for r in front], "q12_frontier.csv")
    op.frontier_figure(front, limits, inp["capex_guidance"], FIG / "q12_frontier.png")


def q13_variance_reduction():
    a, inp, model, _ = ctx()
    x, z = inp["thresholds"]["high"], model["z"]
    n = int(a.num("on_vr_n_paths"))
    caps = [float(v) for v in a.list("on_vr_capex")]
    Z_a, E_a = credit_mc.make_paths(inp, model, n_paths=n, seed=model["seed"] + 5000)
    _, E_p = credit_mc.make_paths(inp, model, n_paths=n, seed=model["seed"] + 6000, antithetic=False)
    Z_q, E_q = credit_mc.make_paths(inp, model, n_paths=n, seed=model["seed"] + 7000, antithetic=False)
    tl = a.num("on_ci_tail")
    df_iid, df_pair = n - 1, n // 2 - 1
    breach = lambda E, c, extra=0.0: (credit.waterfall(E + extra, c, inp)["L"] > x).any(axis=1)
    iid = lambda f: float(f.std(ddof=1) / np.sqrt(len(f)))
    rows = []
    for c in caps:
        f_a, f_p = breach(E_a, c), breach(E_p, c)
        rows.append(vr_summary.row("antithetic", f"P(max L > {x:g}x), capex {c:.0f}", n, iid(f_p), credit_mc.pair_ci(f_a, z)["se"], "fresh run, equal n",
                                   df_iid, df_pair, tl))
    st = collar.strikes(a, inp, model, model["p0"][credit_mc.COMMODITIES.index("aluminum")])
    P_a = credit_mc.simulate_prices(Z_a, model)
    cash = collar.hedge_cash(P_a, model, st["floor_ratio"], st["call_ratio"], a.num("on_vr_collar_ratio"))
    cash_q = collar.hedge_cash(credit_mc.simulate_prices(Z_q, model), model, st["floor_ratio"], st["call_ratio"], a.num("on_vr_collar_ratio"))
    for c in caps:
        lo, hi = breach(E_a, c), breach(E_a, c + a.num("on_capex_step"))
        indep = vr_summary.independent_diff_se(iid(breach(E_p, c)), iid(breach(E_q, c + a.num("on_capex_step"))))
        rows.append(vr_summary.row("CRN", f"P difference, capex {c + a.num('on_capex_step'):.0f} vs {c:.0f}", n, indep, credit_mc.pair_diff_ci(hi, lo, z)["se"],
                                   "same draws vs two independent iid streams", df_iid, df_pair, tl))
        h = breach(E_a, c, cash)
        # F7: the "without" SE uses two independent iid streams (unhedged E_p, hedged E_q with its own prices), not the antithetic run
        rows.append(vr_summary.row("CRN", f"P difference, 50% collar vs none, capex {c:.0f}", n, vr_summary.independent_diff_se(iid(breach(E_p, c)), iid(breach(E_q, c, cash_q))),
                                   credit_mc.pair_diff_ci(h, lo, z)["se"], "same draws vs two independent iid streams", df_iid, df_pair, tl))
    q8 = load_items()["q8_asian"]
    for leg in ("put", "call"):
        rows.append(vr_summary.row("control variate", f"Asian {leg} price, geometric control", int(a.num("on_asian_price_n")), q8[leg]["plain_se"], q8[leg]["cv_se"],
                                   "overnight.q8_asian, same draws", int(a.num("on_asian_price_n")) - 1, int(a.num("on_asian_price_n")) - 2, tl))
    q4 = load_items()["q4_importance"]
    for r in q4["rows_x3"]:
        rows.append(vr_summary.row("importance sampling", f"P(max L > 3x), capex {r['capex']:.0f}", r["n"], r["crude"]["se"], r["is"]["se"], "overnight.q4_importance.rows_x3", r["n"] - 1, r["n"] - 1, tl))
    cf = q4["conforming_case_x5_capex0"]
    rows.append(vr_summary.row("importance sampling", f"P(max L > {cf['x']:g}x), capex 0", cf["n"], cf["crude"]["se"], cf["is"]["se"], "overnight.q4_importance.conforming_case_x5_capex0", cf["n"] - 1, cf["n"] - 1, tl))
    save("q13_variance_reduction", {"rows": rows, "note": "SE with vs without at equal n. Antithetic SE uses pair means; iid SE uses an independent non-antithetic stream. CRN rows compare paired SE with the SE of the same difference from independent streams."})
    table([flat_row(r) for r in rows], "q13_variance_reduction.csv")
    op.vr_figure(rows, FIG / "q13_variance_reduction.png")


ITEMS = [("q2_tail", q2_tail), ("q3_corporate", q3_corporate), ("q4_importance", q4_importance), ("q5_ou", q5_ou),
         ("q6_backtest", q6_backtest), ("q7_collar", q7_collar), ("q8_asian", q8_asian), ("q9_deferral", q9_deferral),
         ("q10_disruption", q10_disruption), ("q11_rates", q11_rates), ("q12_optimize", q12_optimize),
         ("q13_variance_reduction", q13_variance_reduction)]


BETA_ITEMS = {"q2_tail", "q3_corporate", "q4_importance", "q5_ou", "q7_collar", "q9_deferral", "q10_disruption",
              "q11_rates", "q12_optimize"}  # items whose numbers depend on pass-through; q6, q8, q13 run at the legacy beta only
BETA_USED = None


def _set_pass(beta, legacy):
    global BETA, SUFFIX, FIG, TAB, BETA_USED, CALIB
    BETA, BETA_USED, CALIB = beta, beta, None
    SUFFIX = "" if beta == legacy else f"__beta{beta:.2f}"
    sub = "" if not SUFFIX else f"beta_{beta:.2f}"
    FIG = (RES / "figures" / sub) if sub else RES / "figures"
    TAB = (RES / "tables" / sub) if sub else RES / "tables"
    FIG.mkdir(parents=True, exist_ok=True)


FILING_ITEMS = {"q12_optimize"}  # item 7: Q12 frontier at the Note 46.1.3 per-segment pass-through


def _set_custom(beta, suffix):
    """A pass at a per-segment beta (list), saved under item + suffix, figures and tables in a subfolder."""
    global BETA, SUFFIX, FIG, TAB, BETA_USED, CALIB
    BETA, BETA_USED, SUFFIX, CALIB = list(beta), list(beta), suffix, None
    FIG, TAB = RES / "figures" / suffix.strip("_"), RES / "tables" / suffix.strip("_")
    FIG.mkdir(parents=True, exist_ok=True)


CALIB_ITEMS = {"q12_optimize"}  # review fix: Q12 frontier and selection at the annual-scale calibration (decisions 65)


def _set_calib(beta, calib):
    """A pass at pass-through beta and price calibration calib, saved under item + __<calib>_beta<b>."""
    global BETA, SUFFIX, FIG, TAB, BETA_USED, CALIB
    BETA, BETA_USED, CALIB = beta, beta, calib
    SUFFIX = f"__{calib}_beta{beta:.2f}"
    FIG, TAB = RES / "figures" / SUFFIX.strip("_"), RES / "tables" / SUFFIX.strip("_")
    FIG.mkdir(parents=True, exist_ok=True)


def main():
    a = Assumptions()
    legacy = a.num("credit_passthrough_legacy")
    _set_pass(legacy, legacy)
    only = set(sys.argv[sys.argv.index("--items") + 1].split(",")) if "--items" in sys.argv else None
    for name, fn in ITEMS:
        if only is None or name in only:
            print(f"overnight {name} beta {BETA:.2f}", flush=True)
            fn()
    for b in credit_mc.passthrough_values(a, "credit_passthrough_report"):
        if b == legacy:
            continue
        _set_pass(b, legacy)
        for name, fn in ITEMS:
            if name in BETA_ITEMS and (only is None or name in only):
                print(f"overnight {name} beta {BETA:.2f}", flush=True)
                fn()
    from src.credit_passthrough import filing_beta
    _set_custom(filing_beta(a), "__filing")
    for name, fn in ITEMS:
        if name in FILING_ITEMS and (only is None or name in only):
            print(f"overnight {name} beta filing {[round(float(v), 3) for v in BETA]}", flush=True)
            fn()
    for b in credit_mc.passthrough_values(a, "credit_passthrough_report"):
        _set_calib(b, "annual")
        for name, fn in ITEMS:
            if name in CALIB_ITEMS and (only is None or name in only):
                print(f"overnight {name} beta {b:.2f} calibration annual", flush=True)
                fn()
    _set_pass(legacy, legacy)


if __name__ == "__main__":
    main()
