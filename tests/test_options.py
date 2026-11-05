import numpy as np
import pytest

from src import collar, credit, credit_mc, options as o
from src.inputs import Assumptions

F, SIG, T, R = 3061.0, 0.159, 1.0, 0.0538


def test_premiums_equal_within_1e8():
    k = o.zero_cost_call_strike(F, 0.9, SIG, T, R)
    assert abs(o.black76(F, k, SIG, T, R, "call") - o.black76(F, 0.9 * F, SIG, T, R, "put")) < 1e-8
    assert k > F


def test_put_call_parity():
    for K in (2500.0, 3061.0, 3600.0):
        lhs = o.black76(F, K, SIG, T, R, "call") - o.black76(F, K, SIG, T, R, "put")
        assert lhs == pytest.approx(np.exp(-R * T) * (F - K), abs=1e-9)


def test_known_atm_value():
    # ATM Black-76 call = exp(-rT) F (2 N(v/2) - 1); with r = 0, F = 100, v = 0.2: 7.9656
    assert o.black76(100.0, 100.0, 0.2, 1.0, 0.0, "call") == pytest.approx(7.9656, abs=1e-4)


@pytest.mark.parametrize("kind,K", [("call", 3400.0), ("put", 2755.0)])
def test_black76_equals_risk_neutral_mc_within_3se(kind, K):
    z = np.random.default_rng(1).standard_normal(1_000_000)
    FT = o.mc_terminal(F, SIG, T, z)
    pay = np.maximum(FT - K, 0) if kind == "call" else np.maximum(K - FT, 0)
    y = np.exp(-R * T) * pay
    assert abs(y.mean() - o.black76(F, K, SIG, T, R, kind)) < 3 * y.std(ddof=1) / np.sqrt(len(y))


def test_zero_cost_ratio_does_not_depend_on_F_or_r():
    a = o.zero_cost_call_strike(3000.0, 0.9, SIG, T, R) / 3000.0
    b = o.zero_cost_call_strike(2000.0, 0.9, SIG, T, R) / 2000.0
    c = o.zero_cost_call_strike(3000.0, 0.9, SIG, T, 0.0) / 3000.0
    assert a == pytest.approx(b, rel=1e-8) and a == pytest.approx(c, rel=1e-8)


@pytest.fixture(scope="module")
def ctx():
    a = Assumptions()
    inp, model = credit.load_inputs(a), credit_mc.load_model(a)
    Z = credit_mc.make_paths(inp, model, n_paths=20000)[0]
    P = credit_mc.simulate_prices(Z, model)
    return a, inp, model, P, credit_mc.group_ebitda(P, model)


def test_ratio_zero_reproduces_no_hedge_exactly(ctx):
    _, inp, model, P, E = ctx
    cash = collar.hedge_cash(P, model, 0.9, 1.2, 0.0)
    np.testing.assert_array_equal(credit.waterfall(E + cash, 15500.0, inp)["L"], credit.waterfall(E, 15500.0, inp)["L"])


def test_expected_pnl_under_zero_drift_p_is_zero_within_3se(ctx):
    # Under zero-drift GBM, P and Q agree on the futures price, so a zero-cost collar has zero expected payoff.
    _, inp, model, P, _ = ctx
    s = collar.strikes(Assumptions(), inp, model, model["p0"][0])
    cash = collar.hedge_cash(P, model, s["floor_ratio"], s["call_ratio"], 1.0).mean(axis=1)
    half = len(cash) // 2
    pairs = 0.5 * (cash[:half] + cash[half:])
    assert abs(pairs.mean()) < 3 * pairs.std(ddof=1) / np.sqrt(half)


def test_simulated_legs_match_analytic_expectation(ctx):
    a, inp, model, P, _ = ctx
    s = collar.strikes(a, inp, model, model["p0"][0])
    put, call = collar.legs(P, model, s["floor_ratio"], s["call_ratio"])
    want = collar.analytic_leg(model, s["floor_ratio"], s["sigma"], s["T"])
    for leg in (put, call):
        y = leg.mean(axis=1)
        assert abs(y.mean() - want) < 4 * y.std(ddof=1) / np.sqrt(len(y))


def test_collar_legs_rebuild_payoff(ctx):
    _, _, model, P, _ = ctx
    cash = collar.hedge_cash(P, model, 0.9, 1.15, 1.0)
    put, call = collar.legs(P, model, 0.9, 1.15)
    np.testing.assert_allclose(cash, put - call)
    assert ((put == 0) | (call == 0)).all()


def test_hedge_quantity_has_no_basis_factor(ctx):
    _, _, model, _, _ = ctx
    a = Assumptions()
    q = a.num("al_production_kmt", "FY25") * 1000 * a.num("fx_sar_per_usd", "peg") / 1e6
    assert model["q_fx"][0] == pytest.approx(q)


# Q8


def test_geometric_closed_form_vs_mc_within_3se():
    z = np.random.default_rng(2).standard_normal((400_000, 12))
    for kind, K in (("call", 3200.0), ("put", 2755.0)):
        r = o.asian_mc(F, K, SIG, T, R, kind, z)
        assert abs(r["geo_mc"] - r["geo_closed"]) < 3 * r["geo_se"]


def test_geometric_one_date_equals_black76():
    assert o.geometric_asian(F, 3200.0, SIG, T, R, 1, "call") == pytest.approx(o.black76(F, 3200.0, SIG, T, R, "call"), rel=1e-10)


def test_control_variate_reduces_se():
    z = np.random.default_rng(3).standard_normal((50_000, 12))
    for kind, K in (("call", 3200.0), ("put", 2755.0)):
        r = o.asian_mc(F, K, SIG, T, R, kind, z)
        assert r["cv_se"] < r["plain_se"] / 5
        assert abs(r["cv"] - r["plain"]) < 4 * r["plain_se"]


def test_arithmetic_between_geometric_and_european_bounds():
    z = np.random.default_rng(4).standard_normal((200_000, 12))
    Kc, Kp = 3200.0, 2755.0
    c = o.asian_mc(F, Kc, SIG, T, R, "call", z)
    p = o.asian_mc(F, Kp, SIG, T, R, "put", z)
    # Call: geometric <= arithmetic <= European. Put: arithmetic <= geometric, and arithmetic <= European.
    assert c["geo_closed"] <= c["cv"] <= o.black76(F, Kc, SIG, T, R, "call")
    assert p["cv"] <= p["geo_closed"]
    assert p["cv"] <= o.black76(F, Kp, SIG, T, R, "put")


def test_asian_zero_cost_collar_premiums_match_on_frozen_draws():
    z = np.random.default_rng(5).standard_normal((20_000, 12))
    k = o.asian_zero_cost_call_strike(F, 0.9, SIG, T, R, z)
    c = o.asian_mc(F, k, SIG, T, R, "call", z)["cv"]
    p = o.asian_mc(F, 0.9 * F, SIG, T, R, "put", z)["cv"]
    assert abs(c - p) < 1e-3
    assert k < o.zero_cost_call_strike(F, 0.9, SIG, T, R) * 1.02


def test_bridge_reproduces_end_points_and_monthly_law():
    rng = np.random.default_rng(6)
    n, sig, m = 300_000, SIG, 12
    end = F * np.exp(-0.5 * sig**2 + sig * rng.standard_normal(n))
    S = o.bridge_monthly(np.full(n, F), end, sig, m, rng.standard_normal((n, m - 1)))
    np.testing.assert_allclose(S[:, -1], end)
    # Unconditional law: log price at month 6 has variance sigma^2 / 2 and E[S_6] = F.
    x6 = np.log(S[:, 5])
    assert x6.var() == pytest.approx(sig**2 * 0.5, rel=0.01)
    assert S[:, 5].mean() == pytest.approx(F, rel=1e-3)
    # The average on the bridge has the same mean as a direct monthly simulation.
    direct = o.monthly_paths(F, sig, 1.0, m, rng.standard_normal((n, m))).mean(axis=1)
    assert S.mean(axis=1).mean() == pytest.approx(direct.mean(), rel=1e-3)
    assert S.mean(axis=1).std() == pytest.approx(direct.std(), rel=0.01)
