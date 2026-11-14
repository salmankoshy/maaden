import numpy as np
import pytest

from src import credit, credit_mc, disruption as dis
from src.inputs import Assumptions

T = 5


def test_simulated_count_mean_within_3se_of_lambda_t():
    d = dis.predraw(200_000, 30, np.random.default_rng(1))["aluminum"]
    for lam in (0.1, 0.25, 0.5):
        n = dis.event_count(dis.arrival_years(d["gaps"], lam), T)
        assert abs(n.mean() - lam * T) < 3 * n.std(ddof=1) / np.sqrt(len(n))
        # Poisson identity: variance = mean
        assert n.var() == pytest.approx(lam * T, rel=0.02)


def test_max_events_is_enough_for_the_largest_lambda():
    d = dis.predraw(200_000, 30, np.random.default_rng(2))["dap"]
    assert (dis.arrival_years(d["gaps"], 0.5)[:, -1] > T).all()


@pytest.mark.parametrize("law", ["exponential", "triangular"])
def test_duration_mean_within_3se(law):
    u = np.random.default_rng(3).random(500_000)
    d = dis.durations_months(u, 3.0, law)
    assert abs(d.mean() - 3.0) < 3 * d.std(ddof=1) / np.sqrt(len(d))
    assert (d >= 0).all()


def test_duration_variances_match_analytic():
    u = np.random.default_rng(4).random(500_000)
    assert dis.durations_months(u, 3.0, "exponential").var() == pytest.approx(9.0, rel=0.02)
    # Triangular on (0, 2m), mode m: variance m^2 / 6
    assert dis.durations_months(u, 3.0, "triangular").var() == pytest.approx(1.5, rel=0.02)
    assert dis.durations_months(u, 3.0, "triangular").max() <= 6.0


def test_exponential_scale_matches_numpy_scale_convention():
    a = np.random.default_rng(5).exponential(scale=4.0, size=500_000)
    b = dis.durations_months(np.random.default_rng(6).random(500_000), 4.0, "exponential")
    assert abs(a.mean() - b.mean()) < 4 * np.hypot(a.std() / np.sqrt(len(a)), b.std() / np.sqrt(len(b)))


def test_months_by_year_hand_cases():
    # Event 1 starts at 0.5 for 12 months: 6 in year 0 and 6 in year 1. Event 2 starts at 4.75 for 6: 3 in year 4, rest cut.
    s = np.array([[0.5, 4.75, 9.0]])
    d = np.array([[12.0, 6.0, 12.0]])
    np.testing.assert_allclose(dis.months_by_year(s, d, 5, 12)[0], [6, 6, 0, 0, 3])


def test_months_cap_at_full_year():
    s = np.array([[0.0, 0.0]])
    d = np.array([[10.0, 10.0]])
    np.testing.assert_allclose(dis.months_by_year(s, d, 2, 12)[0], [12, 0])


def test_expected_outage_months_matches_renewal_formula():
    # Short events, rare: E[months per year] is about lambda x mean duration; edge cut is small and bounded.
    d = dis.predraw(200_000, 20, np.random.default_rng(7))["aluminum"]
    lam, mean = 0.1, 1.0
    m = dis.months_by_year(dis.arrival_years(d["gaps"], lam), dis.durations_months(d["u"], mean, "exponential"), T, 12)
    total = m.sum(axis=1)
    want = lam * T * mean
    assert abs(total.mean() - want) < 4 * total.std(ddof=1) / np.sqrt(len(total)) + 0.01


@pytest.fixture(scope="module")
def ctx():
    a = Assumptions()
    inp, model = credit.load_inputs(a), credit_mc.load_model(a)
    Z = credit_mc.make_paths(inp, model, n_paths=5000)[0]
    P = credit_mc.simulate_prices(Z, model)
    return inp, model, P, credit_mc.group_ebitda(P, model)


def test_lambda_zero_reproduces_base_exactly(ctx):
    inp, model, P, E = ctx
    d = dis.predraw(len(P), 5, np.random.default_rng(8))
    lost = dis.lost_ebitda(P, model, d, 0.0, 3.0, "exponential", 0.5, T, 12)
    np.testing.assert_array_equal(credit.waterfall(E - lost, 15500.0, inp)["L"], credit.waterfall(E, 15500.0, inp)["L"])


def test_lost_ebitda_identity_for_one_commodity_year(ctx):
    _, model, P, _ = ctx
    d = dis.predraw(len(P), 20, np.random.default_rng(9))
    for c in dis.COMMODITIES:
        d[c]["gaps"][:] = 1e9
    d["aluminum"]["gaps"][:, 0] = 0.0
    d["aluminum"]["u"][:, 0] = 0.5
    lost = dis.lost_ebitda(P, model, d, 1.0, 12.0 / np.log(2), "exponential", 0.25, T, 12)
    # Duration exp median = mean ln 2 = 12 months, starting at time 0: all of year 0 at 25% haircut.
    np.testing.assert_allclose(lost[:, 0], 0.25 * model["rev_sens"][0] * P[:, 0, 0])
    np.testing.assert_allclose(lost[:, 1:], 0.0, atol=1e-9)


def test_haircut_scales_linearly(ctx):
    _, model, P, _ = ctx
    d = dis.predraw(len(P), 20, np.random.default_rng(10))
    a = dis.lost_ebitda(P, model, d, 0.5, 3.0, "triangular", 0.25, T, 12)
    b = dis.lost_ebitda(P, model, d, 0.5, 3.0, "triangular", 0.5, T, 12)
    np.testing.assert_allclose(2 * a, b)
