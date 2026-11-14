import numpy as np
import pytest
from scipy import stats

from src import credit, credit_mc, importance as imp


@pytest.fixture(scope="module")
def ctx():
    return credit.load_inputs(), credit_mc.load_model()


def test_likelihood_ratio_matches_density_ratio():
    z = np.array([[-1.2], [0.0], [2.5]])
    mu = np.array([0.7])
    want = stats.norm.pdf(z[:, 0]) / stats.norm.pdf(z[:, 0], loc=mu[0])
    np.testing.assert_allclose(imp.likelihood_ratio(z, mu), want, rtol=1e-12)


def test_zero_shift_weights_are_one():
    z = np.random.default_rng(1).standard_normal((50, 5, 3))
    np.testing.assert_array_equal(imp.likelihood_ratio(z, np.zeros((5, 3))), np.ones(50))


def test_is_recovers_analytic_gaussian_tail():
    rng = np.random.default_rng(2)
    a, n = 4.0, 200_000
    z = rng.standard_normal((n, 1)) + a
    y = imp.likelihood_ratio(z, np.array([a])) * (z[:, 0] > a)
    assert abs(y.mean() - stats.norm.sf(a)) < 3 * y.std(ddof=1) / np.sqrt(n)
    crude_se = np.sqrt(stats.norm.sf(a) * stats.norm.cdf(a) / n)
    assert y.std(ddof=1) / np.sqrt(n) < crude_se / 10


@pytest.mark.parametrize("x", [3.0, 5.0])
def test_is_and_crude_agree_within_combined_ci_at_200k(ctx, x):
    inp, model = ctx
    r = imp.compare(0.0, inp, model, x, 20_000, 200_000, model["seed"], model["z"])
    assert r["abs_gap"] < r["combined_half_width"]
    assert abs(r["is"]["mean_weight"] - 1) < 4 * r["is"]["mean_weight_se"]
    assert r["se_ratio_crude_over_is"] > 1


def test_crude_conforms_below_five_percent_only_for_the_higher_level(ctx):
    inp, model = ctx
    assert imp.crude(0.0, inp, model, 5.0, 200_000, np.random.default_rng(9), model["z"])["hi"] < 0.05


def test_multilevel_ce_finds_rare_breach_when_pilot_has_none():
    """At pass-through 0.5 and zero capex the 1,000-path pilot has no breaches; multi-level CE still finds a shift
    and IS gives a positive estimate with a finite SE."""
    import numpy as np
    from src import credit, credit_mc, importance
    from src.inputs import Assumptions
    a = Assumptions()
    inp, m = credit.load_inputs(a), credit_mc.load_model(a, beta=0.5)
    x = inp["thresholds"]["high"]
    rng = np.random.default_rng([42, 41])
    one_step = importance.shift_from_pilot(0.0, inp, m, x, 1000, np.random.default_rng([42, 41]))
    assert not np.any(one_step)
    mu = importance.shift_from_pilot(0.0, inp, m, x, 1000, rng, a.num("on_is_ce_rho"), a.num("on_is_ce_max_iter"))
    assert np.abs(mu).sum() > 0
    r = importance.estimate(0.0, inp, m, x, mu, 20000, np.random.default_rng(7), 1.96)
    assert r["p"] > 0 and r["se"] > 0 and r["share_breach_under_shift"] > 0.01
