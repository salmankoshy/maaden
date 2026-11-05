import numpy as np
import pytest

from src import credit, credit_mc, tail


@pytest.fixture(scope="module")
def inp():
    return credit.load_inputs()


@pytest.fixture(scope="module")
def paths(inp):
    _, E = credit_mc.make_paths(inp, credit_mc.load_model(), n_paths=4000)
    return E


def test_es_and_var_on_uniform_known_values():
    u = (np.arange(100_000) + 0.5) / 100_000
    assert tail.var_order(u, 0.95) == pytest.approx(0.95, abs=1e-4)
    assert tail.expected_shortfall(u, 0.95) == pytest.approx(0.975, abs=1e-4)


def test_es_at_least_var(inp, paths):
    for c in (0.0, 10000.0, 20000.0):
        l30 = np.minimum(credit.waterfall(paths, c, inp)["L"][:, -1], 20.0)
        assert tail.expected_shortfall(l30, 0.95) >= tail.var_order(l30, 0.95)


def test_es_infinite_when_inf_in_tail():
    x = np.r_[np.arange(99.0), np.inf]
    assert tail.expected_shortfall(x, 0.95) == float("inf")
    assert np.isfinite(tail.var_order(x, 0.95))


def test_breach_curve_non_increasing_in_x(inp, paths):
    m = credit.waterfall(paths, 15500.0, inp)["L"].max(axis=1)
    c = tail.breach_curve(m, np.linspace(2, 5, 61))
    assert (np.diff(c) <= 0).all()


def test_reverse_stress_zero_capex_matches_scalar_bisection(inp):
    x, tol = inp["thresholds"]["high"], 1e-7
    fn = lambda h: (credit.waterfall(inp["ebitda"] * (1 - h), 0.0, inp)["L"] > x).any()
    lo, hi = 0.0, 1.0
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if fn(mid) else (mid, hi)
    assert tail.reverse_stress(inp["ebitda"], 0.0, inp, x, tol)[0] == pytest.approx(hi, abs=2 * tol)


def test_reverse_stress_zero_capex_matches_closed_form(inp):
    # At zero capex debt falls, so the first year binds; the closed form follows from the waterfall algebra.
    x, tol = inp["thresholds"]["high"], 1e-8
    h = tail.reverse_stress(inp["ebitda"], 0.0, inp, x, tol)[0]
    assert h == pytest.approx(tail.reverse_stress_year1_closed_form(inp["ebitda"], inp, x), abs=1e-6)


def test_reverse_stress_consistent_with_tier1_breakeven(inp):
    # At the Tier 1 breakeven, L_2030 is just above 3.0 with flat EBITDA, so no haircut is needed; slightly below, a small one is.
    x = inp["thresholds"]["high"]
    be = credit.breakeven(inp, 1.0, x)["capex"]
    assert tail.reverse_stress(inp["ebitda"], be, inp, x, 1e-7)[0] == 0.0
    assert 0 < tail.reverse_stress(inp["ebitda"], be - 100.0, inp, x, 1e-7)[0] < 0.02


def test_reverse_stress_path_haircut_is_minimal(inp, paths):
    x = inp["thresholds"]["high"]
    h = tail.reverse_stress(paths[:200], 5000.0, inp, x, 1e-7)
    pos = h > 1e-5
    at = credit.waterfall(paths[:200][pos] * (1 - h[pos])[:, None], 5000.0, inp)["L"]
    below = credit.waterfall(paths[:200][pos] * (1 - h[pos] + 1e-5)[:, None], 5000.0, inp)["L"]
    assert (at > x).any(axis=1).all()
    assert not (below > x).any(axis=1).any()


def test_cfar_sigma_zero_equals_deterministic_sum(inp):
    E = np.full((10, 5), inp["ebitda"])
    fcf = credit.waterfall(E, 15500.0, inp)["fcf"].sum(axis=1)
    want = credit.waterfall(inp["ebitda"], 15500.0, inp)["fcf"].sum()
    assert tail.var_order(fcf, 0.05) == pytest.approx(want)


def test_order_stat_ci_brackets_normal_quantile():
    x = np.random.default_rng(1).standard_normal(100_000)
    lo, hi = tail.order_stat_ci(x, 0.95, 1.96)
    assert lo < 1.6449 < hi
