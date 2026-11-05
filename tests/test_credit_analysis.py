import numpy as np
import pytest

from src import credit, credit_analysis as ca
from src import credit_mc


@pytest.fixture(scope="module")
def ctx():
    inp, model = credit.load_inputs(), credit_mc.load_model()
    return inp, model, ca.load_settings(), inp["thresholds"]["high"]


def test_required_n_formula():
    # z=1.96, s2=0.25, eps=0.005: 1.96^2 * 0.25 / 0.005^2 = 38416
    assert ca.required_n(0.25, 1.96, 0.005) == 38416


def test_required_n_achieves_target():
    s2, z, eps = 0.1234, 1.96, 0.01
    n = ca.required_n(s2, z, eps)
    assert z * np.sqrt(s2 / n) <= eps < z * np.sqrt(s2 / (n - 1))


def test_pilot_shape_and_size(ctx):
    inp, model, st, x = ctx
    p = ca.pilot_sample_size(inp, model, st, x)
    assert p["n0"] == 100
    assert 0 < p["p_pilot"] < 1
    assert p["required_paths_iid"]["absolute"] == ca.required_n(p["s2_iid"], p["z"], p["abs_error"])
    assert p["required_paths_antithetic"]["absolute"] % 2 == 0


def test_variance_reduction_direction(ctx):
    inp, model, st, x = ctx
    r = ca.variance_reduction_report(inp, model, st, x)
    assert r["antithetic"]["se_antithetic"] < r["antithetic"]["se_plain"]
    assert r["crn"]["se_crn_paired"] < r["crn"]["se_independent"]
    assert r["crn"]["difference_p"] > 0


def test_replication_se_falls_with_n(ctx):
    inp, model, st, x = ctx
    rows = ca.replication_curve(inp, model, st, x)
    assert [r["n"] for r in rows] == [1000, 2000, 5000, 10000, 20000, 50000]
    assert rows[-1]["se"] < rows[0]["se"]
    # SE scales like 1/sqrt(n): 50x paths is about 1/sqrt(50) of the SE
    assert rows[-1]["se"] / rows[0]["se"] == pytest.approx(1 / np.sqrt(50), rel=0.25)


def test_ar1_recovers_known_phi():
    rng = np.random.default_rng(1)
    x = np.zeros(5000)
    for t in range(1, len(x)):
        x[t] = 0.9 * x[t - 1] + rng.standard_normal()
    fit = ca._ou_fit(x + 10)
    assert fit["phi"] == pytest.approx(0.9, abs=0.02)
    assert fit["small_sample_bias"] == pytest.approx(-(1 + 3 * fit["phi"]) / fit["n"])
    assert fit["half_life_months"] == pytest.approx(-np.log(2) / np.log(fit["phi"]))


def test_diagnostics_window_and_dap_non_normal():
    out, returns = ca.input_diagnostics()
    assert set(out) == {"aluminum", "dap", "gold"}
    assert all(o["n_returns"] == 201 for o in out.values())
    assert all(len(r) == 201 for r in returns.values())
    assert out["dap"]["lilliefors_p_value"] < 0.05


def test_regression_signs_and_counts(ctx):
    inp, model, _, _ = ctx
    r = ca.regression_sensitivity(inp, model)
    assert r["n_paths"] == 10000
    assert r["uncapped"]["n"] == r["n_paths"] - r["paths_excluded_infinite_L"]
    assert r["capped"]["n"] == r["n_paths"]
    for c in r["capped"]["coefficients"][1:]:
        assert c["hi"] < 0, c["term"]


def test_regression_size_order_follows_ebitda_sensitivity(ctx):
    inp, model, _, _ = ctx
    b = {c["term"]: abs(c["b"]) for c in ca.regression_sensitivity(inp, model)["capped"]["coefficients"]}
    assert b["dap"] > b["aluminum"] > b["gold"]


def test_variance_ratio_near_one_for_random_walk():
    rng = np.random.default_rng(5)
    x = np.cumsum(rng.standard_normal(200_000))
    assert ca.variance_ratio(x, 12) == pytest.approx(1.0, abs=0.03)


def test_crn_ci_is_symmetric_around_difference(ctx):
    inp, model, st, x = ctx
    r = ca.variance_reduction_report(inp, model, st, x)["crn"]
    assert sum(r["ci_crn"]) / 2 == pytest.approx(r["difference_p"])
