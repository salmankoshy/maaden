import numpy as np
import pytest
from scipy import stats

from src import backtest as bt


def test_gbm_simulated_quantiles_match_closed_form():
    z = np.random.default_rng(1).standard_normal(400_000)
    s, h, p0 = 0.05, 12, 100.0
    sims = bt.gbm_quantiles(p0, s, h, z)
    for q in (0.05, 0.95):
        want = p0 * np.exp(-0.5 * s**2 * h + s * np.sqrt(h) * stats.norm.ppf(q))
        assert np.quantile(sims, q) == pytest.approx(want, rel=2e-3)
    assert sims.mean() == pytest.approx(p0, rel=2e-3)


def test_ou_draws_match_ar1_h_step_moments():
    phi, s, theta, x0, h = 0.9, 0.1, 2.0, 2.5, 6
    z = np.random.default_rng(2).standard_normal(400_000)
    d = bt.ou_draws(x0, phi, s, theta, theta, h, z)
    assert d.mean() == pytest.approx(theta + (x0 - theta) * phi**h, abs=1e-3)
    assert d.var() == pytest.approx(s**2 * sum(phi**(2 * k) for k in range(h)), rel=0.01)


def test_ou_draws_h1_iterates_one_step():
    z = np.array([0.3])
    phi, s, theta, x0 = 0.8, 0.2, 1.0, 3.0
    assert bt.ou_draws(x0, phi, s, theta, theta, 1, z)[0] == pytest.approx(theta + phi * (x0 - theta) + s * 0.3)


def test_newey_west_lag0_is_plain_se_and_positive_autocorr_widens():
    x = np.random.default_rng(3).standard_normal(5000)
    assert bt.newey_west_se(x, 0) == pytest.approx(x.std() / np.sqrt(len(x)))
    ar = np.convolve(x, np.ones(12) / 12, mode="valid")
    assert bt.newey_west_se(ar, 11) > bt.newey_west_se(ar, 0) * 2


def test_coverage_near_nominal_when_the_data_really_are_gbm():
    # Known identity: when the model is true, P5-P95 covers 90%. The estimated sigma makes it slightly lower.
    rng = np.random.default_rng(4)
    z = rng.standard_normal(1000)
    all_hits = []
    for _ in range(4):
        r = rng.normal(0, 0.05, 900)
        p = 100 * np.exp(np.cumsum(r - 0.5 * 0.05**2))
        _, hits = bt.rolling(p, np.log(p), 120, 12, z, 0.05, 0.95)
        all_hits.append(hits["gbm"].mean())
    assert np.mean(all_hits) == pytest.approx(0.90, abs=0.03)


def test_fan_width_grows_with_horizon_for_gbm():
    x = np.exp(np.cumsum(np.random.default_rng(5).normal(0, 0.04, 121)))
    z = np.random.default_rng(6).standard_normal(4000)
    f = bt.fan(x, np.log(x), np.ones(24), 24, z, 0.05, 0.95)
    w = np.array(f["gbm_hi"]) - np.array(f["gbm_lo"])
    assert w[-1] > w[0]
