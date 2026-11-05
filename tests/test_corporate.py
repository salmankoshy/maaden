import numpy as np
import pytest

from src import corporate, credit, credit_mc


def test_constant_gap_reproduces_fixed_model_exactly():
    inp, model = credit.load_inputs(), credit_mc.load_model()
    _, E = credit_mc.make_paths(inp, model, n_paths=100)
    g = corporate.annual_gaps([model["corporate"] / 4] * 5, 100, 5, 4, np.random.default_rng(1))
    np.testing.assert_allclose(corporate.replace_gap(E, model["corporate"], g), E, rtol=1e-12)


def test_annual_gap_mean_and_variance_match_identities():
    q = np.array([123.0, 619.0, 702.0, 270.0, 149.0])
    n = 400_000
    g = corporate.annual_gaps(q, n, 1, 4, np.random.default_rng(2)).ravel()
    # Sum of 4 iid draws: mean 4 mu, variance 4 sigma^2 (population variance of the empirical distribution).
    assert abs(g.mean() - 4 * q.mean()) < 4 * g.std() / np.sqrt(n)
    assert g.var() == pytest.approx(4 * q.var(), rel=0.02)


def test_pair_diff_ci_identical_flags_gives_zero():
    f = np.array([1, 0, 1, 1, 0, 0, 1, 0], dtype=bool)
    d = credit_mc.pair_diff_ci(f, f, 1.96)
    assert d["diff"] == 0 and d["se"] == 0 and d["lo"] == 0 and d["hi"] == 0


def test_pair_diff_ci_formula():
    a = np.array([1, 1, 0, 1, 0, 1, 1, 0], dtype=float)
    b = np.array([0, 1, 0, 0, 0, 1, 0, 0], dtype=float)
    d = a - b
    pairs = 0.5 * (d[:4] + d[4:])
    out = credit_mc.pair_diff_ci(a, b, 2.0)
    assert out["diff"] == pytest.approx(pairs.mean())
    assert out["se"] == pytest.approx(pairs.std(ddof=1) / 2.0)
    assert out["hi"] - out["diff"] == pytest.approx(2.0 * out["se"])
