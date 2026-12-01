"""Dec 1 run: Phosphate 3 ramp, named capex cases, H1-26 re-anchor, pair-based CIs. Every new switch, when off,
must reproduce the earlier numbers exactly."""
import numpy as np
import pytest

from src import credit, credit_mc
from src.inputs import Assumptions


@pytest.fixture(scope="module")
def ctx():
    a = Assumptions()
    inp = credit.load_inputs(a)
    m = credit_mc.load_model(a)
    Z = credit_mc.make_draws_for(inp, m, n_paths=400)
    return a, inp, m, Z


# --- item 3: Phosphate 3 ramp -------------------------------------------------------------------------------

def test_ramp_off_is_default_and_identical(ctx):
    a, inp, m, Z = ctx
    assert m["vol_scale"] is None and m["step_dt"] is None
    P = credit_mc.simulate_prices(Z, m)
    legacy = (m["seg_ebitda"] + m["sens"] * (P - m["p0"])).sum(axis=2) - m["corporate"]
    np.testing.assert_array_equal(credit_mc.group_ebitda(P, m), legacy)


def test_ramp_adds_phosphate_volume_only(ctx):
    a, inp, m, Z = ctx
    on = credit_mc.load_model(a, ramp=True)
    P = credit_mc.simulate_prices(Z, m)
    diff = credit_mc.group_ebitda(P, on) - credit_mc.group_ebitda(P, m)
    i = credit_mc.COMMODITIES.index("dap")
    seg_ph = on["seg_ebitda"][i] + on["sens"][i] * (P[:, :, i] - on["p0"][i])
    np.testing.assert_allclose(diff, (on["vol_scale"][:, i] - 1) * seg_ph, rtol=0, atol=1e-9)
    others = [j for j in range(len(credit_mc.COMMODITIES)) if j != i]
    assert (on["vol_scale"][:, others] == 1).all()


def test_ramp_zero_before_first_production_year(ctx):
    a = ctx[0]
    years = credit_mc.model_years(a)
    s = credit_mc.p3_volume_scale(a)[:, credit_mc.COMMODITIES.index("dap")]
    start = int(a.num("p3_first_production_year"))
    assert (s[np.array(years) < start] == 1).all() and (s[np.array(years) >= start] > 1).all()


def test_ramp_rejects_output_before_start(ctx, tmp_path):
    a = ctx[0]
    bad = a.df.copy()
    bad.loc[bad.key == "p3_ramp_share", "value"] = "0.1,0.25,0.5,0.75,0.9"
    p = tmp_path / "a.csv"
    bad.to_csv(p, index=False)
    with pytest.raises(ValueError):
        credit_mc.p3_volume_scale(Assumptions(p))


def test_ramp_margin_at_flat_prices(ctx):
    """At FY25 prices the added EBITDA is ramp share x capacity x FY25 phosphate EBITDA per kt."""
    a, inp, _, _ = ctx
    on = credit_mc.load_model(a, ramp=True)
    p = np.broadcast_to(on["p0"], (1, len(inp["years"]), 3))
    added = credit_mc.group_ebitda(p, on)[0] - inp["ebitda"]
    share = np.array([float(v) for v in a.list("p3_ramp_share")])
    per_kt = a.num("phosphate_ebitda", "FY25") / a.num("dap_production_kmt", "FY25")
    np.testing.assert_allclose(added, share * a.num("p3_capacity_kmt") * per_kt, rtol=1e-9)


# --- plumbing for item 6: full-year steps reproduce the base exactly ---------------------------------------

def test_year_frac_of_ones_reproduces_waterfall(ctx):
    a, inp, m, Z = ctx
    E = credit_mc.group_ebitda(credit_mc.simulate_prices(Z, m), m)
    w0 = credit.waterfall(E, inp["capex_guidance"], inp)
    w1 = credit.waterfall(E, inp["capex_guidance"], {**inp, "year_frac": [1.0] * len(inp["years"])})
    for k in ("D", "interest", "tax", "fcf", "L"):
        np.testing.assert_allclose(w1[k], w0[k], rtol=1e-12)


def test_step_dt_of_ones_reproduces_prices(ctx):
    a, inp, m, Z = ctx
    m1 = {**m, "step_dt": [1.0] * len(inp["years"])}
    np.testing.assert_allclose(credit_mc.simulate_prices(Z, m1), credit_mc.simulate_prices(Z, m), rtol=1e-12)


# --- item 4: named capex cases ------------------------------------------------------------------------------

def test_named_capex_cases_values(ctx):
    a = ctx[0]
    c = credit.named_capex_cases(a)
    assert list(c) == a.list("named_capex_cases")
    assert c["zero"]["capex"] == 0.0
    assert c["fy25_actual"]["capex"] == pytest.approx(sum(a.num(k, "FY25") for k in credit.CAPEX_LINES), abs=0.01)
    assert c["h1_26_runrate"]["capex"] == pytest.approx(2 * sum(a.num(k, "H1-26") for k in credit.CAPEX_LINES))
    assert c["guidance"]["capex"] == a.num("capex_guidance_2026", "FY26")
    assert c["guidance_q1_usd"]["capex"] == pytest.approx(4200 * a.num("fx_sar_per_usd", "peg"))


def test_named_rows_match_grid_rule(ctx):
    from src import credit_passthrough as cp
    a, inp, m, Z = ctx
    E = credit_mc.group_ebitda(credit_mc.simulate_prices(Z, m), m)
    cases = credit.named_capex_cases(a)
    rows = cp.named_rows(E, inp, cases, m["z"])
    x = inp["thresholds"]["high"]
    for name, c in cases.items():
        assert rows[name]["any_year_high"]["p"] == pytest.approx((credit.waterfall(E, c["capex"], inp)["L"] > x).any(axis=1).mean())
    ps = [rows[n]["any_year_high"]["p"] for n in sorted(cases, key=lambda n: cases[n]["capex"])]
    assert ps == sorted(ps)


# --- item 5: pair-based CIs ---------------------------------------------------------------------------------

def test_pair_boot_quantile_ci_brackets_and_handles_inf():
    from src import ci_utils
    rng = np.random.default_rng(0)
    z = rng.standard_normal(5000)
    x = np.concatenate([z, -z])
    lo, hi = ci_utils.pair_boot_quantile_ci(x, 0.95, 300, 1, 0.025)
    assert lo < 1.6449 < hi and hi - lo < 0.2
    x_inf = x.copy()
    x_inf[np.argsort(x)[-800:]] = np.inf  # 8% of the sample infinite: the 95% quantile is +inf
    assert ci_utils.pair_boot_quantile_ci(x_inf, 0.95, 50, 1, 0.025) == [np.inf, np.inf]


def test_pair_bootstrap_wider_than_iid_when_pairs_correlate():
    """Duplicated pairs carry half the information of 2n independent draws; the pair bootstrap must see that."""
    from src import ci_utils, tail
    rng = np.random.default_rng(3)
    u = rng.standard_normal(4000)
    x = np.concatenate([u, u])  # perfectly positively correlated 'pairs'
    lo, hi = ci_utils.pair_boot_quantile_ci(x, 0.95, 400, 2, 0.025)
    ilo, ihi = tail.order_stat_ci(x, 0.95, 1.96)
    assert (hi - lo) > 1.2 * (ihi - ilo)


def test_vrf_ci_contains_point_and_shrinks_with_df():
    from src import ci_utils
    lo1, hi1 = ci_utils.vrf_ci(2.0, 100, 1.0, 50, 0.025)
    lo2, hi2 = ci_utils.vrf_ci(2.0, 10000, 1.0, 5000, 0.025)
    assert lo1 < 4.0 < hi1 and lo2 < 4.0 < hi2 and (hi2 - lo2) < (hi1 - lo1)


def test_chi2_n_range_brackets_point():
    from src import ci_utils
    from src.credit_analysis import required_n
    lo, hi = ci_utils.chi2_n_range(0.25, 99, 1.96, 0.01, 0.025)
    assert lo <= required_n(0.25, 1.96, 0.01) <= hi


# --- item 6: H1-26 re-anchor --------------------------------------------------------------------------------

def test_h1_reanchor_start_leverage(ctx):
    a, inp, _, _ = ctx
    h = credit.h1_reanchor_inputs(inp, a)
    nd = h["borrowings"] - h["cash"] - h["time_deposits"]
    assert nd == pytest.approx(22620.5, abs=0.1)
    assert nd / h["ebitda"] == pytest.approx(1.3776, abs=1e-3)
    assert h["year_frac"][0] == 0.5 and all(f == 1.0 for f in h["year_frac"][1:])
    assert h["ebitda"] == pytest.approx(a.num("group_ebitda", "Q3-25") + a.num("group_ebitda", "Q4-25") + a.num("group_ebitda", "H1-26"), abs=1.0)


def test_h1_model_reproduces_ltm_group_ebitda_at_start_prices(ctx):
    a, inp, _, _ = ctx
    m = credit_mc.load_model(a, anchor="h1_26")
    p = np.broadcast_to(m["p0"], (1, len(inp["years"]), 3))
    np.testing.assert_allclose(credit_mc.group_ebitda(p, m)[0], credit.h1_reanchor_inputs(inp, a)["ebitda"], rtol=1e-9)


def test_half_year_step_variance(ctx):
    """First-step log-price variance is sigma^2 x 0.5 under the re-anchor."""
    a, inp, _, _ = ctx
    m = credit_mc.load_model(a, anchor="h1_26")
    Z = credit_mc.make_draws_for(inp, m, n_paths=40000)
    P = credit_mc.simulate_prices(Z, m)
    v = np.log(P[:, 0, :] / m["p0"]).var(axis=0)
    np.testing.assert_allclose(v, m["sigma"] ** 2 * 0.5, rtol=0.05)


def test_half_year_flows(ctx):
    """With E flat, capex and NCI at zero, H2 debt moves by half a year of interest, tax and EBITDA."""
    a, inp, _, _ = ctx
    h = {**credit.h1_reanchor_inputs(inp, a), "nci": 0.0}
    w = credit.waterfall(h["ebitda"], 0.0, h)
    d0, r, tau = h["borrowings"], h["r"], h["tau"]
    interest = r * d0 * 0.5
    tax = tau * max((h["ebitda"] - h["da"]) * 0.5 - interest, 0)
    assert w["D"][1] == pytest.approx(d0 - (h["ebitda"] * 0.5 - interest - tax))
