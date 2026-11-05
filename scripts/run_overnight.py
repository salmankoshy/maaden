"""Heavy overnight items. Each writes results/overnight/<item>.json, tables and a figure. Never fetches data."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src import backtest, collar, corporate, credit, credit_mc, disruption, importance, options, ou, overnight_plots as op, policy_sim, tail  # noqa: E402
from src.inputs import Assumptions, load_prices, period_months  # noqa: E402
from src.report_utils import save_item  # noqa: E402

RES = ROOT / "results"
FIG = RES / "figures"
TAB = RES / "tables"


def ctx():
    a = Assumptions()
    inp, model = credit.load_inputs(a), credit_mc.load_model(a)
    grid = credit_mc._grid(a, "on_capex_low", "on_capex_high", "on_capex_step")
    return a, inp, model, grid


def table(rows, name):
    TAB.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(TAB / name, index=False, lineterminator="\n")


def q2_tail():
    a, inp, model, grid = ctx()
    _, E = credit_mc.make_paths(inp, model)
    xs = model["curve_x"]
    st = {"q": a.num("on_tail_q"), "cap": a.num("on_tail_cap_x"), "z": model["z"], "n_boot": int(a.num("on_tail_n_boot")),
          "seed": model["seed"], "x_stress": inp["thresholds"]["high"], "tol": a.num("on_tail_tol"), "xs": xs}
    rows = [tail.capex_row(E, c, inp, st) for c in grid]
    closed = tail.reverse_stress_year1_closed_form(inp["ebitda"], inp, inp["thresholds"]["high"])
    save_item("q2_tail", {"x_grid": xs, "q": st["q"], "cap_x": st["cap"], "n_paths": model["n_paths"], "rows": rows,
                          "reverse_stress_zero_capex_closed_form": closed})
    table([{k: v for k, v in r.items() if k != "breach_curve"} for r in rows], "q2_tail_metrics.csv")
    table([{"capex": r["capex"], **{f"x{x:.2f}": p for x, p in zip(xs, r["breach_curve"])}} for r in rows], "q2_breach_surface.csv")
    op.tail_figure(rows, xs, inp["capex_guidance"], FIG / "q2_tail.png")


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
                     **{f"diff_{k}": v for k, v in credit_mc.pair_diff_ci(alt, base, z).items()}})
    save_item("q3_corporate", {"quarters": quarters, "quarterly_gaps": q, "fixed_gap": model["corporate"],
                               "annual_mean_implied": q.mean() * a.num("on_quarters_per_year"),
                               "annual_gap_mean": gaps.mean(), "annual_gap_sd": gaps.std(), "threshold": x, "rows": rows})
    table(rows, "q3_corporate.csv")
    op.corporate_figure(rows, x, inp["capex_guidance"], FIG / "q3_corporate.png")


def q4_importance():
    a, inp, model, grid = ctx()
    pilot, n, z, seed = int(a.num("on_is_pilot_n")), int(a.num("on_is_n")), model["z"], model["seed"]
    x, alt = inp["thresholds"]["high"], a.num("on_is_x_alt")
    rows = [importance.compare(c, inp, model, x, pilot, n, seed, z) for c in grid if c <= a.num("on_is_capex_high")]
    conforming = importance.compare(0.0, inp, model, alt, pilot, n, seed, z)
    meets = [r["capex"] for r in rows if r["crude"]["hi"] < 0.05]
    save_item("q4_importance", {"rows_x3": rows, "conforming_case_x5_capex0": conforming,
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
    curve = {}
    for c in (10000.0, inp["capex_guidance"], 20000.0):
        curve[str(c)] = {"gbm": [float((credit.waterfall(E_gbm, c, inp)["L"].max(axis=1) > v).mean()) for v in xs]}
        for spec in ("c", "hat"):
            curve[str(c)][f"ou_{spec}"] = [float((credit.waterfall(Es[spec], c, inp)["L"].max(axis=1) > v).mean()) for v in xs]
    pct = {k: np.percentile(E, [5, 50, 95], axis=0)[:, -1].tolist() for k, E in (("gbm", E_gbm), ("ou_c", Es["c"]), ("ou_hat", Es["hat"]))}
    save_item("q5_ou", {"threshold": x, "fit": specs, "half_life_bootstrap_months_kendall": boot, "rows": rows, "x_grid": xs,
                        "breach_curves": curve, "ebitda_2030_p5_p50_p95": pct,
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
        hit = lambda lo, hi: float(((act >= np.array(lo)) & (act <= np.array(hi))).mean())
        fans[c] = {**f, "actual": act.tolist(), "dates": [str(d)[:7] for d in fut.index.values],
                   "share_months_inside_gbm": hit(f["gbm_lo"], f["gbm_hi"]), "share_months_inside_ou": hit(f["ou_lo"], f["ou_hi"])}
    save_item("q6_backtest", {"target_coverage": high - low, "window_months": window, "horizon_months": h, "rolling": overall,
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
    save_item("q7_collar", out)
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
    save_item("q8_asian", {"spot": spot, "sigma": sigma, "r": r, "months": m, "K_put": floor * spot, "K_call": k_c, "call_ratio": ratio_c,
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
                                 "ebitda_forgone_per_year": credit_mc.pair_ci_mean(forgone, z),
                                 "mean_backlog_2030": float(sim["backlog"][:, -1].mean()),
                                 "share_paths_backlog_2030": float((sim["backlog"][:, -1] > 0).mean())})
    save_item("q9_deferral", {"threshold": x, "lag_years": lag, "rows": rows,
                              "caveat": "Backlog unspent at 2030 flatters 2030 debt; the mean is reported per row."})
    table([{k: (v if not isinstance(v, dict) else v["mean"]) for k, v in r.items()} for r in rows], "q9_deferral.csv")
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
                    for c in grid:
                        flags = (credit.waterfall(E - lost, c, inp)["L"] > x).any(axis=1)
                        rows.append({"capex": float(c), "lambda": lam, "mean_months": m, "law": law, "haircut": h, "p": float(flags.mean()),
                                     **credit_mc.pair_diff_ci(flags, base[float(c)], z), "lost_per_year": float(lost.mean())})
    save_item("q10_disruption", {"threshold": x, "rows": rows, "event_counts": counts, "citations": "historical event citations TODO (Salman)",
                                 "basis": "Revenue lost at realized price, costs fixed. Grid is scenario, not a calibrated frequency."})
    table(rows, "q10_disruption.csv")
    op.disruption_figure(rows, inp["capex_guidance"], x, FIG / "q10_disruption.png")


ITEMS = [("q2_tail", q2_tail), ("q3_corporate", q3_corporate), ("q4_importance", q4_importance), ("q5_ou", q5_ou),
         ("q6_backtest", q6_backtest), ("q7_collar", q7_collar), ("q8_asian", q8_asian), ("q9_deferral", q9_deferral),
         ("q10_disruption", q10_disruption)]


def main():
    for name, fn in ITEMS:
        print(f"overnight {name}")
        fn()


if __name__ == "__main__":
    main()
