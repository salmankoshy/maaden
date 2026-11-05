import numpy as np
import pytest

from src import credit, credit_mc, optimize as op
from src.inputs import Assumptions


def test_eta_hand_value():
    # k = 2, alpha = 0.05, n0 = 10: (0.1)^(-2/9) = 1.6681; eta = 0.33405
    assert op.eta(0.05, 2, 10) == pytest.approx(0.5 * (0.1 ** (-2 / 9) - 1), rel=1e-12)
    assert op.eta(0.05, 2, 10) == pytest.approx(0.33405, abs=1e-4)


def test_kn_keeps_both_identical_configs_within_tolerance():
    # Two configs with known identical means: the choice is close to a coin flip, and either pick is within delta. With
    # delta = 0.1 sd, the band at r = 25 is about delta / (2 r) x h2 S2 / delta^2 = 2.0, against a mean difference of sd 0.28,
    # so neither is eliminated that early. A wide delta may eliminate inside the indifference zone, which KN permits.
    picks = []
    both_kept = []
    for seed in range(300):
        Y = np.random.default_rng(seed).normal(0.0, 1.0, (2000, 2))
        picks.append(op.kn(Y, 0.05, 0.1, 20)["best"])
        both_kept.append(len(op.kn(Y[:25], 0.05, 0.1, 20)["survivors"]) == 2)
    assert 0.4 < np.mean(picks) < 0.6
    assert np.mean(both_kept) > 0.99


def test_kn_correct_selection_at_least_nominal_with_slippage():
    hits = []
    delta, k = 0.5, 4
    means = np.array([0.0, delta, delta, delta])
    for seed in range(300):
        Y = np.random.default_rng(1000 + seed).normal(means, 1.0, (4000, k))
        hits.append(op.kn(Y, 0.05, delta, 20)["best"] == 0)
    assert np.mean(hits) >= 0.95


def test_kn_clear_winner_stops_early():
    Y = np.random.default_rng(1).normal([0.0, 5.0, 5.0], 1.0, (10_000, 3))
    r = op.kn(Y, 0.05, 0.5, 20)
    assert r["survivors"] == [0] and r["reps_used"] < 100


def test_kn_handles_exact_duplicates_without_error():
    y = np.random.default_rng(2).normal(0, 1, (500, 1))
    r = op.kn(np.hstack([y, y]), 0.05, 0.5, 20)
    assert r["survivors"] == [0, 1] and r["reps_used"] == 500


def test_subset_keeps_best_and_drops_clearly_worse():
    Y = np.random.default_rng(3).normal([0.0, 0.0, 3.0], 1.0, (200, 3))
    r = op.subset(Y, 0.05, 10, 10, 200)
    assert 2 not in r["survivors"]
    assert r["history"][0]["reps"] == 10


def test_subset_contains_best_at_least_nominal():
    hits = []
    for seed in range(300):
        Y = np.random.default_rng(2000 + seed).normal([0.0, 0.5, 0.5, 0.5], 1.0, (10, 4))
        hits.append(0 in op.subset(Y, 0.05, 10, 10, 10)["survivors"])
    assert np.mean(hits) >= 0.95


def test_frontier_known_function_and_edges():
    f = lambda c: c / 100.0
    assert op.frontier(f, 0.0, 100.0, 0.25, 0.01) == pytest.approx(25.0, abs=0.02)
    assert op.frontier(f, 10.0, 100.0, 0.05, 0.01) is None
    assert op.frontier(f, 0.0, 100.0, 2.0, 0.01) == 100.0


@pytest.fixture(scope="module")
def ctx():
    a = Assumptions()
    inp, model = credit.load_inputs(a), credit_mc.load_model(a)
    Z, E = credit_mc.make_paths(inp, model, n_paths=6000)
    P = credit_mc.simulate_prices(Z, model)
    s = np.full(E.shape, 0.04)
    w = op.world(E, P, s, model, 0.9, 1.1227, inp, 0.83, 0.04, 0.05, [0.0, 0.5])
    return inp, w


def _front(inp, w, cfg, limit, roic=0.0):
    return op.frontier(lambda c: op.breach_p(w, cfg, c, inp, roic, 2, 3.0), 0.0, 22000.0, limit, 25.0)


def test_frontier_monotone_in_policy_strength(ctx):
    inp, w = ctx
    none = {"hedge": 0.0, "trigger": None, "defer": 0.0, "swap": 0.0}
    hedged = [_front(inp, w, {**none, "hedge": h}, 0.25) for h in (0.0, 0.5, 0.75)]
    assert hedged[0] <= hedged[1] <= hedged[2]
    deferred = [_front(inp, w, {**none, "trigger": t, "defer": f}, 0.25) for t, f in ((None, 0.0), (2.25, 0.3), (2.0, 0.5))]
    assert deferred[0] <= deferred[1] <= deferred[2]


def test_no_policy_config_matches_base_rate_world(ctx):
    inp, w = ctx
    cfg = {"hedge": 0.0, "trigger": None, "defer": 0.0, "swap": 0.0}
    # Short rate equals s0 here, so the all-in rate is the constant effective rate.
    np.testing.assert_array_equal(op.run(w, cfg, 15500.0, inp, 0.1, 2)["L"], credit.waterfall(w["E"], 15500.0, inp)["L"])


def test_cost_components_rebuild_and_no_policy_costs_nothing(ctx):
    inp, w = ctx
    none = {"hedge": 0.0, "trigger": None, "defer": 0.0, "swap": 0.0}
    c, _ = op.path_cost(w, none, 15500.0, inp, 0.1, 2)
    assert (c == 0).all()
    cfg = {"hedge": 0.5, "trigger": 2.25, "defer": 0.3, "swap": 0.5}
    c, parts = op.path_cost(w, cfg, 15500.0, inp, 0.1, 2)
    np.testing.assert_allclose(c, parts["hedge"] + parts["forgone"] + parts["swap"])
    assert parts["forgone"].mean() > 0 and parts["swap"].mean() != 0


def test_pair_means_layout():
    np.testing.assert_allclose(op.pair_means(np.array([1.0, 2.0, 3.0, 4.0])), [2.0, 3.0])


def test_ucb_frontier_is_no_larger_than_point_frontier(ctx):
    inp, w = ctx
    cfg = {"hedge": 0.5, "trigger": None, "defer": 0.0, "swap": 0.0}
    z = 1.96
    assert op.breach_ucb(w, cfg, 8000.0, inp, 0.1, 2, 3.0, z) >= op.breach_p(w, cfg, 8000.0, inp, 0.1, 2, 3.0)
    point = _front(inp, w, cfg, 0.25)
    ucb = op.frontier(lambda c: op.breach_ucb(w, cfg, c, inp, 0.1, 2, 3.0, z), 0.0, 22000.0, 0.25, 25.0)
    assert ucb <= point
