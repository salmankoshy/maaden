"""Review fixes (decisions 65-68): annual-scale calibration, new-capex EBITDA, selection helpers, IS diagnostics."""
import numpy as np
import pytest

from src import credit, credit_mc, credit_passthrough, importance, optimize
from src.inputs import Assumptions


@pytest.fixture(scope="module")
def a():
    return Assumptions()


@pytest.fixture(scope="module")
def est(a):
    return credit_mc.calibration_estimates(a)


def test_non_overlapping_years_is_returns_over_horizon(est):
    assert est["n_non_overlapping_years"] == est["n_monthly_returns"] // est["horizon_months"]
    assert est["n_overlapping_changes"] == est["n_monthly_returns"] + 1 - est["horizon_months"]


def test_monthly_estimates_match_the_base_model(a, est):
    m = credit_mc.load_model(a)
    assert np.allclose([est["monthly"]["sigma"][c] for c in credit_mc.COMMODITIES], m["sigma"])
    assert np.allclose(est["monthly"]["corr_matrix"], m["corr"])


def test_intervals_contain_their_estimates(est):
    for scale in ("monthly", "annual"):
        for c, (lo, hi) in est[scale]["sigma_ci"].items():
            assert lo < est[scale]["sigma"][c] < hi
        for k, (lo, hi) in est[scale]["corr_ci"].items():
            assert lo < est[scale]["corr"][k] < hi


def test_annual_interval_wider_than_monthly(est):
    for c in credit_mc.COMMODITIES:
        w = lambda s: est[s]["sigma_ci"][c][1] - est[s]["sigma_ci"][c][0]
        assert w("annual") > w("monthly")


def test_calib_switches_only_what_it_names(a, est):
    base = credit_mc.load_model(a)
    ann = np.array([est["annual"]["sigma"][c] for c in credit_mc.COMMODITIES])
    v, c, both = (credit_mc.load_model(a, calib=k) for k in ("annual_vol", "annual_corr", "annual"))
    assert np.allclose(v["sigma"], ann) and np.allclose(v["corr"], base["corr"])
    assert np.allclose(c["sigma"], base["sigma"]) and np.allclose(c["corr"], est["annual"]["corr_matrix"])
    assert np.allclose(both["sigma"], ann) and np.allclose(both["corr"], est["annual"]["corr_matrix"])
    with pytest.raises(ValueError):
        credit_mc.load_model(a, calib="weekly")


def test_capex_return_shape(a):
    r = credit_mc.capex_return(1000.0, a, 5)
    lag, roic = int(a.num("capex_return_lag_years")), a.num("capex_return_roic")
    assert np.all(r[:lag - 1] == 0)
    assert np.allclose(np.diff(r[lag - 1:]), roic * 1000.0)
    assert np.all(credit_mc.capex_return(0.0, a, 5) == 0)


def test_block_with_zero_ebitda_add_reproduces_block(a):
    inp = credit.load_inputs(a)
    m = credit_mc.load_model(a, beta=0.75)
    m = {**m, "capex_grid": m["capex_grid"][::11]}
    _, E = credit_mc.make_paths(inp, m, n_paths=2000)
    be = credit.breakeven_table(inp)
    credit_passthrough.ZERO_HIT_K = a.num("zero_hit_bound_k")
    b0 = credit_passthrough.block(E, inp, m, [0.05], be)
    b1 = credit_passthrough.block(E, inp, m, [0.05], be, lambda c: np.zeros(len(inp["years"])))
    assert b0["capex_grid"] == b1["capex_grid"] and b0["headline"] == b1["headline"]


def test_capex_return_lowers_breach(a):
    inp = credit.load_inputs(a)
    m = credit_mc.load_model(a, beta=0.75)
    _, E = credit_mc.make_paths(inp, m, n_paths=4000)
    c = inp["capex_guidance"]
    p0 = (credit.waterfall(E, c, inp)["L"] > 3.0).any(axis=1).mean()
    p1 = (credit.waterfall(E + credit_mc.capex_return(c, a, len(inp["years"])), c, inp)["L"] > 3.0).any(axis=1).mean()
    assert p1 < p0


def test_named_rows_carry_funding_gap(a):
    inp = credit.load_inputs(a)
    m = credit_mc.load_model(a)
    _, E = credit_mc.make_paths(inp, m, n_paths=2000)
    credit_passthrough.ZERO_HIT_K = a.num("zero_hit_bound_k")
    rows = credit_passthrough.named_rows(E, inp, credit.named_capex_cases(a), m["z"])
    assert rows["zero"]["funding_gap"]["p"] == 0
    assert rows["guidance"]["funding_gap"]["p"] > rows["fy25_actual"]["funding_gap"]["p"]


def test_distinct_groups_identical_outputs():
    f = [np.array([0, 1, 0]), np.array([1, 1, 0]), np.array([0, 1, 0]), np.array([1, 1, 0])]
    assert optimize.distinct(f) == [[0, 2], [1, 3]]


def test_batch_means_drops_partial_batch():
    assert np.allclose(optimize.batch_means(np.arange(7.0), 3), [1.0, 4.0])


def test_diagnose_flags_failed_weights_and_bounds_zero_hits():
    row = {"n": 200, "is": {"mean_weight": 0.03, "mean_weight_se": 0.01, "effective_sample_size": 11.0},
           "crude": {"p": 0.0, "hi": 0.0}}
    importance.diagnose(row, 1000, 3, 1.96)
    assert not row["is_reliable"] and not row["is"]["weight_check_ok"] and not row["is"]["ess_ok"]
    assert row["crude"]["hi"] == pytest.approx(3 / 200) and row["crude"]["zero_hit_bound"]
    good = {"n": 200, "is": {"mean_weight": 1.01, "mean_weight_se": 0.01, "effective_sample_size": 5000.0},
            "crude": {"p": 0.05, "hi": 0.06}}
    assert importance.diagnose(good, 1000, 3, 1.96)["is_reliable"]
