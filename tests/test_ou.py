import numpy as np
import pandas as pd
import pytest

from src import credit, credit_mc, ou
from src.inputs import Assumptions, load_prices


def test_sigma_zero_converges_to_theta():
    x = ou.simulate_log(5.0, 8.0, 0.7, 0.0, np.zeros((3, 200)), 1.0)
    np.testing.assert_allclose(x[:, -1], 8.0, atol=1e-10)
    # Deterministic path: theta + (x0 - theta) exp(-kappa t)
    t = np.arange(1, 201)
    np.testing.assert_allclose(x[0], 8.0 + (5.0 - 8.0) * np.exp(-0.7 * t), rtol=1e-12)


def test_long_run_variance_within_4se_of_analytic():
    kappa, sigma, n = 1.3, 0.4, 200_000
    z = np.random.default_rng(1).standard_normal((n, 40))
    x = ou.simulate_log(0.0, 0.0, kappa, sigma, z, 0.5)[:, -1]
    want = sigma**2 / (2 * kappa)
    se = x.var(ddof=1) * np.sqrt(2 / (n - 1))
    assert abs(x.var(ddof=1) - want) < 4 * se


def test_transition_matches_exact_conditional_moments():
    kappa, sigma, theta, dt, x0, n = 0.8, 0.3, 1.0, 1.0, 2.0, 300_000
    z = np.random.default_rng(2).standard_normal(n)
    x = ou.step(np.full(n, x0), theta, kappa, sigma, z, dt)
    a = np.exp(-kappa * dt)
    assert abs(x.mean() - (theta + (x0 - theta) * a)) < 4 * x.std() / np.sqrt(n)
    assert x.var() == pytest.approx(sigma**2 * (1 - a**2) / (2 * kappa), rel=0.01)


def test_kendall_formula():
    assert ou.kendall(0.9, 100) == pytest.approx(0.9 + 3.7 / 100)


def test_ar1_recovers_parameters_and_kendall_reduces_bias():
    phi, theta, s = 0.95, 2.0, 0.1
    rng = np.random.default_rng(3)
    n, reps = 200, 400
    hats, cs = [], []
    for _ in range(reps):
        x = np.empty(n + 1)
        x[0] = theta
        e = rng.normal(0, s, n)
        for t in range(n):
            x[t + 1] = theta + phi * (x[t] - theta) + e[t]
        y, lag = x[1:], x[:-1]
        h = np.cov(lag, y, ddof=1)[0, 1] / np.var(lag, ddof=1)
        hats.append(h)
        cs.append(ou.kendall(h, n))
    assert abs(np.mean(cs) - phi) < abs(np.mean(hats) - phi)
    assert np.mean(hats) < phi


def test_continuous_mapping_round_trip():
    kappa, sigma, dt = 0.5, 0.2, 1 / 12
    a = np.exp(-kappa * dt)
    s = sigma * np.sqrt((1 - a**2) / (2 * kappa))
    k2, s2 = ou.continuous_params(a, s, dt)
    assert k2 == pytest.approx(kappa) and s2 == pytest.approx(sigma)


def test_half_life_identity():
    assert ou.half_life(0.5) == pytest.approx(1.0)
    assert ou.half_life(1.01) == float("inf")


def test_real_prices_identity_and_gap_interpolation():
    idx = pd.date_range("2025-01-01", periods=12, freq="MS")
    cpi = pd.Series(np.full(12, 100.0), index=idx)
    px = pd.DataFrame({"a": np.arange(1.0, 13.0)}, index=idx)
    np.testing.assert_allclose(ou.real_log_prices(px, cpi, "FY25")["a"].values, np.log(px["a"].values))
    gap = pd.Series([100.0, np.nan, 121.0], index=idx[:3])
    assert ou.fill_cpi_gaps(gap).iloc[1] == pytest.approx(110.0)
    tail_gap = pd.Series([100.0, np.nan], index=idx[:2])
    assert np.isnan(ou.fill_cpi_gaps(tail_gap).iloc[1])


def test_fitted_model_and_crn_simulation():
    a = Assumptions()
    px, cpi = load_prices(), ou.load_cpi()
    fitted = ou.fit_model(a, px, cpi, "hat")
    model, inp = credit_mc.load_model(a), credit.load_inputs(a)
    Z, _ = credit_mc.make_paths(inp, model, n_paths=2000)
    P = ou.simulate_prices(Z, model, fitted)
    assert P.shape == (2000, 5, 3) and (P > 0).all()
    assert fitted["end"] == "2026-09-01"
    assert np.allclose(np.diag(fitted["corr"]), 1)
    for c in credit_mc.COMMODITIES:
        assert 0 < fitted["params"][c]["adf_p_value"] < 1


def test_bootstrap_half_life_brackets_for_strong_reversion():
    rng = np.random.default_rng(4)
    x = np.zeros(600)
    for t in range(599):
        x[t + 1] = 0.8 * x[t] + rng.standard_normal()
    b = ou.bootstrap_half_life(x, 200, np.random.default_rng(42), 0.025)
    assert b["half_life_lo"] < ou.half_life(0.8) < b["half_life_hi"]
    assert b["share_resamples_no_reversion"] == 0
