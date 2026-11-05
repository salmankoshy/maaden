import numpy as np
import pandas as pd
import pytest

from src import credit, credit_mc, policy_sim, rates
from src.inputs import Assumptions

K, TH, S, DT = 0.4, 0.03, 0.01, 1 / 12


def test_sigma_zero_is_deterministic_mean_reversion():
    x = rates.simulate_monthly(0.05, K, TH, 0.0, np.random.default_rng(1).standard_normal((3, 60)), DT)
    t = DT * np.arange(1, 61)
    want = TH + (0.05 - TH) * np.exp(-K * t)
    for row in x:
        np.testing.assert_allclose(row, want, rtol=1e-12)


def test_long_run_variance_within_4se():
    z = np.random.default_rng(2).standard_normal((100_000, 480))
    x = rates.simulate_monthly(TH, K, TH, S, z, DT)[:, -1]
    se = x.var(ddof=1) * np.sqrt(2 / (len(x) - 1))
    assert abs(x.var(ddof=1) - S**2 / (2 * K)) < 4 * se


def test_fit_recovers_known_parameters():
    z = np.random.default_rng(3).standard_normal((1, 6000))
    x = np.concatenate([[TH], rates.simulate_monthly(TH, K, TH, S, z, DT)[0]])
    f = rates.fit_vasicek(x, DT)
    assert f["kappa"] == pytest.approx(K, rel=0.35)
    assert f["sigma"] == pytest.approx(S, rel=0.05)
    assert f["theta"] == pytest.approx(TH, abs=0.003)


def test_fit_rejects_no_mean_reversion():
    with pytest.raises(ValueError):
        rates.fit_vasicek(np.exp(np.linspace(0, 2, 100)), DT)


def test_zcb_closed_form_vs_mc_within_3se():
    n = 40_000
    z = np.random.default_rng(4).standard_normal((n, 60))
    z_fine = z  # monthly grid; the integral is trapezoid with error well under the MC SE at these rates
    x = rates.simulate_monthly(0.05, K, TH, S, z_fine, DT)
    x = np.concatenate([np.full((n, 1), 0.05), x], axis=1)
    integral = DT * (x[:, 1:] + x[:, :-1]).sum(axis=1) / 2
    d = np.exp(-integral)
    assert abs(d.mean() - rates.zcb(0.05, K, TH, S, 5.0)) < 3 * d.std(ddof=1) / np.sqrt(n)


def test_zcb_unit_at_zero_and_flat_when_no_vol():
    assert rates.zcb(0.05, K, TH, S, 0.0) == pytest.approx(1.0)
    assert rates.zcb(TH, K, TH, 0.0, 3.0) == pytest.approx(np.exp(-TH * 3), rel=1e-12)


def test_par_swap_values_to_zero_and_flat_curve():
    k = rates.par_swap_rate(0.05, K, TH, S, 5)
    p = [rates.zcb(0.05, K, TH, S, t) for t in range(1, 6)]
    assert k * sum(p) + p[-1] == pytest.approx(1.0, abs=1e-12)
    assert rates.par_swap_rate(TH, K, TH, 0.0, 5) == pytest.approx(np.exp(TH) - 1, rel=1e-10)


def test_annual_average_shape_and_values():
    m = np.arange(24.0).reshape(1, 24)
    np.testing.assert_allclose(rates.annual_average(m, 12), [[5.5, 17.5]])


def test_monthly_mean_ignores_blank_days():
    s = rates.load_monthly("sofr_daily.csv", 100.0)
    assert s.loc["2018-04-01":].notna().all()
    assert 0 < s.max() < 0.1


@pytest.fixture(scope="module")
def ctx():
    a = Assumptions()
    inp, model = credit.load_inputs(a), credit_mc.load_model(a)
    return inp, credit_mc.make_paths(inp, model, n_paths=2000)[1]


def test_swap_at_zero_reproduces_floating_exactly(ctx):
    inp, E = ctx
    s = np.random.default_rng(5).normal(0.04, 0.01, E.shape)
    float_rate = rates.effective_rate(s, inp["r"], 0.8, 0.04)
    swap0 = rates.effective_rate(s, inp["r"], 0.8, 0.04, 0.0, 0.05)
    np.testing.assert_array_equal(float_rate, swap0)
    np.testing.assert_array_equal(policy_sim.simulate(E, 15500.0, inp, rate=swap0)["L"], policy_sim.simulate(E, 15500.0, inp, rate=float_rate)["L"])


def test_no_rate_risk_reproduces_deterministic_base(ctx):
    inp, E = ctx
    s = np.full(E.shape, 0.04)
    r = rates.effective_rate(s, inp["r"], 0.8, 0.04)
    np.testing.assert_array_equal(r, np.full(E.shape, inp["r"]))
    np.testing.assert_array_equal(policy_sim.simulate(E, 15500.0, inp, rate=r)["D"], credit.waterfall(E, 15500.0, inp)["D"])


def test_full_swap_removes_rate_randomness():
    s = np.random.default_rng(6).normal(0.04, 0.01, (100, 5))
    r = rates.effective_rate(s, 0.05, 1.0, 0.04, 1.0, 0.045)
    np.testing.assert_allclose(r, 0.055)


def test_floating_share_transmits_shock_at_share():
    assert rates.effective_rate(0.05, 0.06, 0.8, 0.04) == pytest.approx(0.06 + 0.8 * 0.01)
