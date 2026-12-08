"""Pass-through axis: Tier 2 breach probabilities as a function of beta (share of a price move reaching EBITDA).

Every beta uses the same pre-drawn shocks (seed, CRN), so differences across beta are paired. beta = 1.0 is the
fixed-cost stress and reproduces the legacy stochastic.* numbers exactly."""
import numpy as np

from src import credit, credit_mc
from src.inputs import Assumptions, load_prices


def key(beta):
    return f"{beta:.2f}"


def frontier_from_grid(rows, lim):
    """Largest grid capex whose UCB <= lim (s*), plus the sampling range: largest capex with p <= lim and with
    LCB <= lim. None when no grid point qualifies. Grid resolution = capex step."""
    def last(field):
        ok = [r["capex"] for r in rows if r[field] <= lim]
        return max(ok) if ok else None
    return {"s_star_ucb": last("hi"), "s_star_point": last("p"), "s_star_lcb": last("lo")}


ZERO_HIT_K = None  # set from assumptions in results()


def ci(flags, z):
    """Pair-mean CI; with zero hits the upper bound is the rule of three over the n/2 independent pairs, k/(n/2), not 0."""
    r = credit_mc.pair_ci(flags, z)
    if r["hits"] == 0 and ZERO_HIT_K is not None:
        r["hi"] = ZERO_HIT_K / (r["n"] // 2)
        r["zero_hit_bound"] = True
    return r


def _e(E, c, ebitda_add):
    return E if ebitda_add is None else E + ebitda_add(c)


def breach_grid(E, inp, capex_grid, x, z, ebitda_add=None):
    rows = []
    for c in capex_grid:
        L = credit.waterfall(_e(E, c, ebitda_add), c, inp)["L"]
        rows.append({"capex": float(c), **ci((L > x).any(axis=1), z)})
    return rows


def block(E, inp, model, limits, breakevens, ebitda_add=None):
    """Full result set at one beta: zero-capex breach, breach vs capex at both thresholds, frontier, headline,
    funding gap at zero capex, EBITDA spread. ebitda_add: optional capex -> EBITDA added per year (decisions 66)."""
    z = model["z"]
    grids = {k: breach_grid(E, inp, model["capex_grid"], x, z, ebitda_add) for k, x in inp["thresholds"].items()}
    w0 = credit.waterfall(_e(E, 0.0, ebitda_add), 0.0, inp)
    return {
        "zero_capex": {k: ci((w0["L"] > x).any(axis=1), z) for k, x in inp["thresholds"].items()},
        "funding_gap_zero_capex": ci(credit.funding_gap(w0["D"], inp)["gap"], z),
        "capex_grid": grids,
        "frontier": {k: {str(lim): frontier_from_grid(grids[k], lim) for lim in limits} for k in inp["thresholds"]},
        "headline": credit_mc.headline(E, inp, model, breakevens, ebitda_add),
        "ebitda_2030_p5_p50_p95": np.percentile(E[:, -1], model["ebitda_pct"]).tolist(),
        "ebitda_2030_p5_p50_p95_ci": [v[-1] for v in credit_mc.ebitda_pct_ci(E, model).values()],
        "share_paths_ebitda_nonpositive": ci((E <= 0).any(axis=1), z),
        "one_year_ebitda_sd_first_order": dict(zip(credit_mc.COMMODITIES, model["sens"] * model["p0"] * model["sigma"])),
    }


def nested_check(Z_small, Z_big, inp, models, z):
    """The grid draws are the first n_small/2 antithetic pairs of the larger run (same seed, NumPy fills in order), so
    the two estimates are nested, not independent. Compare the first block with the rest of the large run, at zero
    and guidance capex, paired-pair-mean normal intervals (decision 72)."""
    h_s, h_b = len(Z_small) // 2, len(Z_big) // 2
    out = {"nested": bool(np.array_equal(Z_small[:h_s], Z_big[:h_s])), "n_small": len(Z_small), "n_big": len(Z_big), "rows": []}
    x = inp["thresholds"]["high"]
    for name, m in models.items():
        E = credit_mc.group_ebitda(credit_mc.simulate_prices(Z_big, m), m)
        for cap in (0.0, inp["capex_guidance"]):
            f = (credit.waterfall(E, cap, inp)["L"] > x).any(axis=1).astype(float)
            pm = (f[:h_b] + f[h_b:]) / 2
            first, rest = pm[:h_s], pm[h_s:]
            se = float(np.sqrt(first.var(ddof=1) / len(first) + rest.var(ddof=1) / len(rest)))
            d = float(first.mean() - rest.mean())
            out["rows"].append({"case": name, "capex": float(cap), "p_small": float(first.mean()), "p_rest": float(rest.mean()),
                                "p_big": float(pm.mean()), "diff": d, "se": se, "lo": d - z * se, "hi": d + z * se,
                                "z": d / se if se > 0 else 0.0})
    return out


def any_breach(E, capex, inp, x):
    return (credit.waterfall(E, capex, inp)["L"] > x).any(axis=1)


def ramp_section(a, inp, report, limits, breakevens, f_beta, paths):
    """Phosphate 3 ramp on vs off, same pre-drawn shocks: full Tier 2 block at each reported beta and the filing case,
    paired differences (on - off) at zero capex and at the guidance marker, and the deterministic path at FY25 prices."""
    z, x = credit_mc.load_model(a)["z"], inp["thresholds"]["high"]
    scale = credit_mc.p3_volume_scale(a)
    i_ph = credit_mc.COMMODITIES.index("dap")
    by_beta, paired = {}, {}
    for b in report:
        off, on = credit_mc.load_model(a, beta=b), credit_mc.load_model(a, beta=b, ramp=True)
        E0, E1 = paths(off), paths(on)
        by_beta[key(b)] = block(E1, inp, on, limits, breakevens)
        paired[key(b)] = {lbl: credit_mc.pair_diff_ci(any_breach(E1, c, inp, x), any_breach(E0, c, inp, x), z)
                          for lbl, c in (("zero_capex", 0.0), ("guidance", inp["capex_guidance"]))}
    f_on = credit_mc.load_model(a, beta=f_beta, ramp=True)
    on1 = credit_mc.load_model(a, ramp=True)
    p_flat = np.broadcast_to(on1["p0"], (1, len(inp["years"]), len(on1["p0"])))
    e_on = credit_mc.group_ebitda(p_flat, on1)[0]
    q = a.row("dap_production_kmt", credit.FY)
    return {"note": "Phosphate 3 Phase 1 volume ramp (p3_* rows; capacity and ramp shape are ASSUMPTION rows, start year sourced). "
                    "New tonnes earn FY25 phosphate EBITDA per tonne and follow DAP at beta x revenue slope. Same draws as the ramp-off blocks.",
            "volume_scale_phosphate": scale[:, i_ph].tolist(), "years": inp["years"],
            "margin_sar_m_per_kmt": a.sar_m("phosphate_ebitda", credit.FY) / float(q.value),
            "added_ebitda_flat_prices": (e_on - inp["ebitda"]).tolist(),
            "by_beta": by_beta,
            "filing_note_46_1_3": block(paths(f_on), inp, f_on, limits, breakevens),
            "paired_on_minus_off": paired,
            "deterministic_flat_prices": {"ebitda_path_on": e_on.tolist(),
                                          "L_guidance_off": credit.waterfall(inp["ebitda"], inp["capex_guidance"], inp)["L"].tolist(),
                                          "L_guidance_on": credit.waterfall(e_on, inp["capex_guidance"], inp)["L"].tolist()}}


def named_rows(E, inp, cases, z, ebitda_add=None):
    """Breach at each named capex case on one set of EBITDA paths: any year above each threshold, and 2030 above the
    high one, plus the share of paths whose cumulative deficit exceeds the committed funding stock (funding gap).
    Pair-mean CIs; zero hits get the rule-of-three bound."""
    out = {}
    for name, c in cases.items():
        w = credit.waterfall(_e(E, c["capex"], ebitda_add), c["capex"], inp)
        L = w["L"]
        out[name] = {"capex": c["capex"], **{f"any_year_{k}": ci((L > x).any(axis=1), z) for k, x in inp["thresholds"].items()},
                     "end_2030_high": ci(L[:, -1] > inp["thresholds"]["high"], z),
                     "funding_gap": ci(credit.funding_gap(w["D"], inp)["gap"], z)}
    return out


def named_capex_section(a, inp, report, f_beta, paths):
    """Item 4: named capex cases beside the guidance marker, at each reported beta and the filing case, ramp off and on,
    same draws; plus deterministic L2030 at flat FY25 prices."""
    cases = credit.named_capex_cases(a)
    z = credit_mc.load_model(a)["z"]
    models = {key(b): b for b in report}
    models["filing"] = f_beta
    out = {}
    for name, b in models.items():
        out[name] = {r: named_rows(paths(credit_mc.load_model(a, beta=b, ramp=(r == "ramp_on"))), inp, cases, z)
                     for r in ("ramp_off", "ramp_on")}
    on1 = credit_mc.load_model(a, ramp=True)
    e_on = credit_mc.group_ebitda(np.broadcast_to(on1["p0"], (1, len(inp["years"]), len(on1["p0"]))), on1)[0]
    det = {name: {"L_path_ramp_off": credit.waterfall(inp["ebitda"], c["capex"], inp)["L"].tolist(),
                  "L_path_ramp_on": credit.waterfall(e_on, c["capex"], inp)["L"].tolist()} for name, c in cases.items()}
    return {"cases": cases, "by_beta": out, "deterministic_flat_prices": det,
            "note": "Flat annual capex 2026-2030 at each case; same pre-drawn shocks as every Tier 2 block. 'filing' = Note 46.1.3 per-segment pass-through."}


def h1_section(a, inp, report, limits, breakevens, paths):
    """Item 6 sensitivity: start at 30-Jun-26 (interim balance sheet, LTM-to-Q2-26 segment EBITDA, Pink Sheet LTM average
    as start price), first step H2-26. Same pre-drawn shocks; the first shock is scaled to a half year. FY25 stays the base."""
    inp_h1 = credit.h1_reanchor_inputs(inp, a)
    liquid = inp_h1["cash"] + inp_h1["time_deposits"]
    by_beta, named = {}, {}
    cases = credit.named_capex_cases(a)
    for b in report:
        m = credit_mc.load_model(a, beta=b, anchor="h1_26")
        E = paths(m)
        by_beta[key(b)] = block(E, inp_h1, m, limits, breakevens)
        named[key(b)] = named_rows(E, inp_h1, cases, m["z"])
    m1 = credit_mc.load_model(a, anchor="h1_26")
    return {"note": "Labelled sensitivity, not the base: opening balance sheet 30-Jun-26 (interim, unaudited), EBITDA anchor LTM Q3-25..Q2-26, "
                    "first model step H2-26 (flows x year fraction), tests at each 31 December 2026-2030. Rate, tax, D&A, NCI and undrawn "
                    "facilities stay FY25 / 31-Dec-25. The 'Tier 1 breakeven' headline row uses the FY25 base breakeven capex.",
            "net_debt": inp_h1["borrowings"] - liquid, "ltm_ebitda": inp_h1["ebitda"],
            "leverage_at_anchor": (inp_h1["borrowings"] - liquid) / inp_h1["ebitda"],
            "interim_h1_26_ebitda_check": a.num("group_ebitda", credit.H1),
            "year_frac": inp_h1["year_frac"], "p0_ltm_pink": dict(zip(credit_mc.COMMODITIES, m1["p0"].tolist())),
            "seg_ebitda_ltm": dict(zip(credit_mc.COMMODITIES, m1["seg_ebitda"].tolist())), "corporate_ltm": m1["corporate"],
            "deterministic_L_guidance": credit.waterfall(inp_h1["ebitda"], inp["capex_guidance"], inp_h1)["L"].tolist(),
            "by_beta": by_beta, "named_capex": named}


def filing_beta(a=None):
    """Per-segment pass-through implied by FY25 FS Note 46.1.3: sensitivity / (10% x FY25 segment revenue). Read decisions 58
    before using it: the note's base covers only part of phosphate revenue."""
    a = a or Assumptions()
    shock = a.num("commodity_sens_price_move")
    filing = np.array([a.num("commodity_sens_10pct", s) for s in credit_mc.COMMODITIES])
    sales = np.array([a.num(a.str("commodity_sens_segment_sales", s), "FY25") for s in credit_mc.COMMODITIES])
    return filing / (sales * shock)


def results(inp, breakevens, a=None):
    global ZERO_HIT_K
    a = a or Assumptions()
    ZERO_HIT_K = a.num("zero_hit_bound_k")
    grid = credit_mc.passthrough_values(a, "credit_passthrough_grid")
    report = credit_mc.passthrough_values(a, "credit_passthrough_report")
    limits = [float(v) for v in a.list("on_opt_limits_sensitivity")]
    base = credit_mc.load_model(a)
    Z = credit_mc.make_draws_for(inp, base)
    x_hi = inp["thresholds"]["high"]

    def paths(model):
        return credit_mc.group_ebitda(credit_mc.simulate_prices(Z, model), model)

    # Surface over the full beta grid: P(max L > high) by capex, plus zero-capex at both thresholds.
    surface = []
    flags0 = {}
    for b in grid:
        m = credit_mc.load_model(a, beta=b)
        E = paths(m)
        row = {"beta": b, "rows": breach_grid(E, inp, m["capex_grid"], x_hi, m["z"])}
        surface.append(row)
        flags0[b] = (credit.waterfall(E, 0.0, inp)["L"] > x_hi).any(axis=1)
    lo_b, hi_b = min(grid), max(grid)
    paired = credit_mc.pair_diff_ci(flags0[hi_b], flags0[lo_b], base["z"])

    by_beta, gold_fixed, start_2026, severance = {}, {}, {}, {}
    start_named, calib_blocks, calib_named, roic_blocks, roic_named = {}, {"annual": {}, "annual_corr": {}, "annual_vol": {}}, {}, {}, {}
    cases = credit.named_capex_cases(a)
    years_n = len(inp["years"])

    def roic_add(c):
        return credit_mc.capex_return(c, a, years_n)
    px = load_prices()
    p_2026 = np.array([float(px.loc[a.str("price_anchor_date"), c]) for c in credit_mc.COMMODITIES])
    inp_sev = credit.severance_fixed_inputs(inp, a)
    floor_blocks, fit_blocks, sweep = {}, {}, {}
    seg_floor = a.num("sens_seg_ebitda_floor")
    fit_alt = a.str("sens_fit_start_alt")
    sweep_x = [float(v) for v in a.list("sens_threshold_sweep")]
    lim_main = a.num("on_opt_limit")
    for b in report:
        m = credit_mc.load_model(a, beta=b)
        E = paths(m)
        by_beta[key(b)] = block(E, inp, m, limits, breakevens)
        g = credit_mc.load_model(a, beta=[b, b, 1.0])
        gold_fixed[key(b)] = block(paths(g), inp, g, limits, breakevens)
        s = credit_mc.load_model(a, beta=b, p0=p_2026)
        Es = paths(s)
        start_2026[key(b)] = block(Es, inp, s, limits, breakevens)
        start_named[key(b)] = named_rows(Es, inp, cases, s["z"])
        severance[key(b)] = block(E, inp_sev, m, limits, breakevens)
        for cal in calib_blocks:
            mc = credit_mc.load_model(a, beta=b, calib=cal)
            Ec = paths(mc)
            calib_blocks[cal][key(b)] = block(Ec, inp, mc, limits, breakevens)
            if cal == "annual":
                calib_named[key(b)] = named_rows(Ec, inp, cases, mc["z"])
        roic_blocks[key(b)] = block(E, inp, m, limits, breakevens, roic_add)
        floor_blocks[key(b)] = block(credit_mc.group_ebitda(credit_mc.simulate_prices(Z, m), m, seg_floor), inp, m, limits, breakevens)
        mf = credit_mc.load_model(a, beta=b, fit_start=fit_alt)
        fit_blocks[key(b)] = {"sigma": dict(zip(credit_mc.COMMODITIES, mf["sigma"].tolist())), **block(paths(mf), inp, mf, limits, breakevens)}
        sweep[key(b)] = []
        for x in sweep_x:
            rows = breach_grid(E, inp, m["capex_grid"], x, m["z"])
            w0 = credit.waterfall(E, 0.0, inp)["L"]
            wg = credit.waterfall(E, inp["capex_guidance"], inp)["L"]
            sweep[key(b)].append({"threshold": x, "zero_capex": ci((w0 > x).any(axis=1), m["z"]),
                                  "guidance": ci((wg > x).any(axis=1), m["z"]), "frontier": frontier_from_grid(rows, lim_main)})
        roic_named[key(b)] = named_rows(E, inp, cases, m["z"], roic_add)
    # Per-segment pass-through implied by FY25 FS Note 46.1.3 (10% price move, costs held constant): filing / model slope.
    shock = a.num("commodity_sens_price_move")
    filing = np.array([a.num("commodity_sens_10pct", s) for s in credit_mc.COMMODITIES])
    model_10 = base["rev_sens"] * shock * base["p0_fy25"]
    sales_10 = np.array([a.num(a.str("commodity_sens_segment_sales", s), "FY25") for s in credit_mc.COMMODITIES]) * shock
    f_beta = filing_beta(a)
    fm = credit_mc.load_model(a, beta=f_beta)
    filing_case = {"note": "per-segment pass-through = Note 46.1.3 sensitivity / (10% x FY25 segment revenue); "
                           "cross-check against the model's price slope in beta_vs_model_slope. The note's price and volume "
                           "basis is not stated",
                   "beta_by_segment": dict(zip(credit_mc.COMMODITIES, f_beta.tolist())),
                   "beta_vs_model_slope": dict(zip(credit_mc.COMMODITIES, (filing / model_10).tolist())),
                   "segment_sales_10pct_sar_m": dict(zip(credit_mc.COMMODITIES, sales_10.tolist())),
                   "model_10pct_sar_m": dict(zip(credit_mc.COMMODITIES, model_10.tolist())),
                   "filing_10pct_sar_m": dict(zip(credit_mc.COMMODITIES, filing.tolist())),
                   "block": block(paths(fm), inp, fm, limits, breakevens)}
    # Item 7: the same case at on_opt_n_paths (100,000) antithetic paths, seed as Tier 2, fresh draws at that size
    n_big = int(a.num("on_opt_n_paths"))
    Z_big = credit_mc.make_draws_for(inp, base, n_paths=n_big)
    filing_case["block_100k"] = {"n_paths": n_big, **block(credit_mc.group_ebitda(credit_mc.simulate_prices(Z_big, fm), fm), inp, fm, limits, breakevens)}
    nested = nested_check(Z, Z_big, inp, {**{key(b): credit_mc.load_model(a, beta=b) for b in report}, "filing": fm}, base["z"])
    del Z_big
    ramp = ramp_section(a, inp, report, limits, breakevens, f_beta, paths)
    named = named_capex_section(a, inp, report, f_beta, paths)
    h1 = h1_section(a, inp, report, limits, breakevens, paths)
    return {
        "named_capex": named,
        "grid": grid, "report": report, "limits": limits, "threshold_high": x_hi, "n_paths": base["n_paths"], "seed": base["seed"],
        "surface_high": surface,
        "zero_capex_paired_diff_high": {"beta_hi": hi_b, "beta_lo": lo_b, **paired},
        "grid_vs_100k": nested,
        "by_beta": by_beta,
        "p3_ramp": ramp,
        "sensitivity": {
            "gold_beta_1": {"note": "aluminium and phosphate at beta, gold at 1.0 (gold costs do not move with gold)", "by_beta": gold_fixed},
            "start_prices_2026": {"note": "start from price_anchor_date prices; segment EBITDA moved by beta x revenue slope",
                                  "p0": dict(zip(credit_mc.COMMODITIES, p_2026.tolist())),
                                  "p0_fy25": dict(zip(credit_mc.COMMODITIES, base["p0_fy25"].tolist())),
                                  "by_beta": start_2026, "named_capex": start_named},
            "calibration": {"note": "Base = monthly sigma and correlation. 'annual' = sigma and correlation from overlapping 12-month log "
                                    "changes; 'annual_corr' and 'annual_vol' change one of the two. Same pre-drawn shocks (decisions 65).",
                            "estimates": credit_mc.calibration_estimates(a),
                            "annual": {"by_beta": calib_blocks["annual"], "named_capex": calib_named},
                            "annual_corr": {"by_beta": calib_blocks["annual_corr"]},
                            "annual_vol": {"by_beta": calib_blocks["annual_vol"]}},
            "capex_return": {"note": "New capex earns capex_return_roic from capex_return_lag_years after it is spent; same draws (decisions 66).",
                             "roic": a.num("capex_return_roic"), "lag_years": int(a.num("capex_return_lag_years")),
                             "added_ebitda_at_guidance": credit_mc.capex_return(inp["capex_guidance"], a, years_n).tolist(),
                             "by_beta": roic_blocks, "named_capex": roic_named},
            "segment_ebitda_floor": {"note": "each segment's EBITDA floored at sens_seg_ebitda_floor, a curtailment proxy; same draws (decisions 71)",
                                     "floor": seg_floor, "by_beta": floor_blocks},
            "fit_window": {"note": "GBM sigma and correlation fitted from sens_fit_start_alt instead of price_fit_start; same draws (decisions 71)",
                           "fit_start": fit_alt, "by_beta": fit_blocks},
            "threshold_sweep": {"note": "breach and 5% grid frontier at each leverage threshold; base EBITDA paths (decisions 71)",
                                "limit": lim_main, "by_beta": sweep},
            "filing_note_46_1_3": filing_case,
            "h1_26_reanchor": h1,
            "severance_fixed": {"note": "severance fee as fixed annual charge at FY25 level; tau on income without it",
                                "tau_ex_severance": inp_sev["tau"], "fixed_charge": inp_sev["tax_fixed"], "by_beta": severance},
        },
    }
