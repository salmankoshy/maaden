import numpy as np
import pytest

from src import credit, credit_mc, credit_passthrough, disruption, passthrough
from src.inputs import Assumptions


@pytest.fixture(scope="module")
def ctx():
    a = Assumptions()
    inp = credit.load_inputs(a)
    return a, inp


def test_beta_one_matches_fixed_cost_formula(ctx):
    a, inp = ctx
    m = credit_mc.load_model(a, beta=1.0)
    Z = credit_mc.make_draws_for(inp, m, n_paths=200)
    P = credit_mc.simulate_prices(Z, m)
    legacy = (m["seg_ebitda"] + m["rev_sens"] * (P - m["p0"])).sum(axis=2) - m["corporate"]
    np.testing.assert_allclose(credit_mc.group_ebitda(P, m), legacy, rtol=0, atol=1e-9)


def test_default_beta_is_legacy(ctx):
    a, _ = ctx
    np.testing.assert_array_equal(credit_mc.load_model(a)["beta"], np.full(3, a.num("credit_passthrough_legacy")))


def test_beta_zero_gives_constant_ebitda(ctx):
    a, inp = ctx
    m = credit_mc.load_model(a, beta=0.0)
    Z = credit_mc.make_draws_for(inp, m, n_paths=200)
    E = credit_mc.group_ebitda(credit_mc.simulate_prices(Z, m), m)
    assert np.ptp(E) == pytest.approx(0.0, abs=1e-9)
    assert E[0, 0] == pytest.approx(m["seg_ebitda"].sum() - m["corporate"])


def test_breach_monotone_in_beta_on_common_draws(ctx):
    a, inp = ctx
    base = credit_mc.load_model(a)
    Z = credit_mc.make_draws_for(inp, base, n_paths=4000)
    x = inp["thresholds"]["high"]
    ps = []
    for b in credit_mc.passthrough_values(a, "credit_passthrough_grid"):
        m = credit_mc.load_model(a, beta=b)
        E = credit_mc.group_ebitda(credit_mc.simulate_prices(Z, m), m)
        ps.append([(credit.waterfall(E, c, inp)["L"] > x).any(axis=1).mean() for c in (0.0, 10000.0)])
    ps = np.array(ps)
    assert (np.diff(ps, axis=0) >= 0).all()


def test_start_price_override_at_fy25_is_identity(ctx):
    a, _ = ctx
    m = credit_mc.load_model(a, beta=0.75)
    m2 = credit_mc.load_model(a, beta=0.75, p0=m["p0_fy25"])
    np.testing.assert_allclose(m2["seg_ebitda"], m["seg_ebitda"])


def test_disruption_loss_independent_of_beta(ctx):
    a, inp = ctx
    m1, m5 = credit_mc.load_model(a, beta=1.0), credit_mc.load_model(a, beta=0.5)
    Z = credit_mc.make_draws_for(inp, m1, n_paths=100)
    P = credit_mc.simulate_prices(Z, m1)
    drawn = disruption.predraw(len(P), 5, np.random.default_rng(1))
    args = (drawn, 0.5, 3.0, "exponential", 0.5, len(inp["years"]), 12)
    np.testing.assert_allclose(disruption.lost_ebitda(P, m1, *args), disruption.lost_ebitda(P, m5, *args))


def test_regression_interval_and_counts():
    r = passthrough.results()
    seg = r["segments"]
    assert seg["aluminum"]["price_x_volume"]["n"] == 6
    assert seg["dap"]["price_x_volume"]["n"] == 4
    for c in seg.values():
        for spec in ("price_x_volume", "price_only"):
            s = c[spec]
            assert s["lo"] < s["slope"] < s["hi"]


def test_frontier_from_grid():
    rows = [{"capex": c, "p": p, "lo": p - 0.01, "hi": p + 0.01} for c, p in ((0, 0.01), (500, 0.035), (1000, 0.045), (1500, 0.06))]
    f = credit_passthrough.frontier_from_grid(rows, 0.05)
    assert f == {"s_star_ucb": 500, "s_star_point": 1000, "s_star_lcb": 1500}
    assert credit_passthrough.frontier_from_grid(rows, 0.0)["s_star_ucb"] is None


def test_debt_currency_split(ctx):
    a, _ = ctx
    d = credit.debt_currency(a)
    assert d["sum_usd_m"] == pytest.approx(d["stated_total_usd_m"], abs=0.05)
    assert d["usd_share_total"] == pytest.approx(0.471, abs=0.001)
    assert d["usd_share_floating"] == pytest.approx(0.422, abs=0.001)
    assert d["fixed_share_note_35_11"] == pytest.approx(9643.64 / 32528.83, abs=0.001)  # Note 46.1.2 fixed-rate borrowings
    # Note 35.11 total in SAR at the peg matches the principal row used everywhere else
    assert d["stated_total_usd_m"] * a.num("fx_sar_per_usd", "peg") == pytest.approx(a.num("debt_principal_total", "31-Dec-25"), abs=0.1)


def test_severance_fixed_inputs(ctx):
    a, inp = ctx
    s = credit.severance_fixed_inputs(inp, a)
    assert s["tax_fixed"] == a.num("severance_fees", "FY25")
    assert 0 < s["tau"] < inp["tau"]
    w = credit.waterfall(inp["ebitda"], 0.0, s)
    assert (w["tax"] >= s["tax_fixed"]).all()


def test_zero_hits_use_rule_of_three():
    credit_passthrough.ZERO_HIT_K = 3.0
    r = credit_passthrough.ci(np.zeros(1000, dtype=bool), 1.96)
    assert r["hi"] == pytest.approx(0.006) and r["zero_hit_bound"]


def test_zero_hit_bounds_applied_recursively():
    from src.report_utils import zero_hit_bounds
    d = {"a": [{"hits": 0, "n": 1000, "p": 0.0, "lo": 0.0, "hi": 0.0}], "b": {"hits": 2, "n": 10, "hi": 0.4}}
    out = zero_hit_bounds(d, 3)
    assert out["a"][0]["hi"] == pytest.approx(0.006) and out["a"][0]["zero_hit_bound"]
    assert out["b"] == d["b"]
    assert d["a"][0]["hi"] == 0.0  # input not mutated


def test_filing_case_uses_segment_revenue(ctx):
    a, _ = ctx
    shock = a.num("commodity_sens_price_move")
    for seg, sales, expect in (("aluminum", "al_sales", 0.916), ("dap", "phosphate_sales", 0.166), ("gold", "bmnm_sales", 1.000)):
        beta = a.num("commodity_sens_10pct", seg) / (shock * a.num(sales, "FY25"))
        assert beta == pytest.approx(expect, abs=0.001)


def test_rate_sensitivity_vs_filing(ctx):
    a, inp = ctx
    r = credit.rate_sensitivity_vs_filing(inp, a)
    assert r["31-Dec-25"]["model_variable_year_end"] == pytest.approx(228.85, abs=0.01)
    assert r["31-Dec-25"]["filing"] == 333.83
    for per in ("31-Dec-25", "31-Dec-24"):  # company figure exceeds 100bp on every year-end balance
        assert r[per]["filing"] > r[per]["all_principal_year_end"] > r[per]["model_variable_year_end"]
