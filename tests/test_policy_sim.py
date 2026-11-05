import numpy as np
import pytest

from src import credit, credit_mc, policy_sim as ps
from src.inputs import Assumptions


@pytest.fixture(scope="module")
def ctx():
    a = Assumptions()
    inp, model = credit.load_inputs(a), credit_mc.load_model(a)
    return inp, credit_mc.make_paths(inp, model, n_paths=4000)[1]


def test_no_policy_reproduces_waterfall_exactly(ctx):
    inp, E = ctx
    base = credit.waterfall(E, 15500.0, inp)
    sim = ps.simulate(E, 15500.0, inp)
    for k in ("D", "L", "interest", "tax", "fcf"):
        np.testing.assert_array_equal(sim[k], base[k])


def test_defer_fraction_zero_is_no_policy_exactly(ctx):
    inp, E = ctx
    base = credit.waterfall(E, 15500.0, inp)
    sim = ps.simulate(E, 15500.0, inp, trigger=2.0, defer=0.0, roic=0.15)
    np.testing.assert_array_equal(sim["L"], base["L"])
    np.testing.assert_array_equal(sim["D"], base["D"])


def test_scalar_rate_matches_waterfall_rate(ctx):
    inp, E = ctx
    np.testing.assert_array_equal(ps.simulate(E, 9000.0, inp, rate=0.07)["D"], credit.waterfall(E, 9000.0, inp, rate=0.07)["D"])
    arr = np.full(E.shape, 0.07)
    np.testing.assert_array_equal(ps.simulate(E, 9000.0, inp, rate=arr)["D"], credit.waterfall(E, 9000.0, inp, rate=0.07)["D"])


def test_roic_zero_has_no_ebitda_cost(ctx):
    inp, E = ctx
    sim = ps.simulate(E, 15500.0, inp, trigger=2.0, defer=0.5, roic=0.0)
    np.testing.assert_array_equal(sim["E"], E)
    assert (sim["backlog"] > 0).any()
    assert (sim["ebitda_forgone"] == 0).all()


def test_hand_computed_deferral_path():
    # Flat earnings, trigger always hit: backlog grows by f x capex a year, forgone EBITDA lags it by 2 years.
    inp = {"r": 0.0, "years": [1, 2, 3, 4], "cash": 0.0, "time_deposits": 0.0, "borrowings": 300.0, "ebitda": 100.0, "tau": 0.0, "da": 0.0, "nci": 0.0}
    sim = ps.simulate(np.full(4, 100.0), 200.0, inp, trigger=1.0, defer=0.5, roic=0.1)
    np.testing.assert_allclose(sim["backlog"], [100, 200, 300, 400])
    np.testing.assert_allclose(sim["capex"], [100, 100, 100, 100])
    np.testing.assert_allclose(sim["ebitda_forgone"], [0, 0, 10, 20])
    np.testing.assert_allclose(sim["D"], [300, 300, 300, 310, 330])


def test_catch_up_repays_backlog_once_below_trigger():
    # Base leverage 3x triggers a deferral in year 1, then cash generation takes it below the trigger.
    inp = {"r": 0.0, "years": [1, 2, 3, 4], "cash": 0.0, "time_deposits": 0.0, "borrowings": 300.0, "ebitda": 100.0, "tau": 0.0, "da": 0.0, "nci": 0.0}
    sim = ps.simulate(np.full(4, 100.0), 10.0, inp, trigger=2.9, defer=0.5, roic=0.0)
    np.testing.assert_allclose(sim["backlog"], [5, 0, 0, 0])
    np.testing.assert_allclose(sim["capex"], [5, 15, 10, 10])
    assert sim["capex"].sum() == pytest.approx(40)


def test_capex_is_conserved_with_backlog(ctx):
    inp, E = ctx
    sim = ps.simulate(E, 15500.0, inp, trigger=2.25, defer=0.3, roic=0.1)
    np.testing.assert_allclose(sim["capex"].sum(axis=-1) + sim["backlog"][..., -1], 5 * 15500.0)


def test_higher_roic_never_lowers_forgone_ebitda(ctx):
    inp, E = ctx
    lo = ps.simulate(E, 15500.0, inp, trigger=2.25, defer=0.3, roic=0.05)["ebitda_forgone"].mean()
    hi = ps.simulate(E, 15500.0, inp, trigger=2.25, defer=0.3, roic=0.15)["ebitda_forgone"].mean()
    assert hi > lo > 0
