import numpy as np
import pytest

from src import credit_mc, vr_summary as vr


def test_vrf_is_squared_se_ratio():
    assert vr.vrf(2.0, 1.0) == pytest.approx(4.0)
    assert vr.vrf(1.0, 0.0) == float("inf")


def test_independent_diff_se_formula():
    assert vr.independent_diff_se(3.0, 4.0) == pytest.approx(5.0)


def test_antithetic_removes_all_variance_for_a_linear_function():
    # Known identity: f(Z) + f(-Z) is constant for linear f, so pair means have zero variance.
    z = np.random.default_rng(1).standard_normal(5000)
    v = 2.0 + 3.0 * np.concatenate([z, -z])
    assert credit_mc.pair_ci_mean(v, 1.96)["se"] == pytest.approx(0.0, abs=1e-12)


def test_antithetic_reduces_variance_for_a_monotone_function():
    # For monotone f, Cov(f(Z), f(-Z)) <= 0, so antithetic SE <= iid SE at equal n.
    rng = np.random.default_rng(2)
    z = rng.standard_normal(50_000)
    anti = credit_mc.pair_ci_mean(np.exp(np.concatenate([z, -z])), 1.96)["se"]
    plain = np.exp(rng.standard_normal(100_000)).std(ddof=1) / np.sqrt(100_000)
    assert anti < plain


def test_crn_gives_zero_se_for_identical_systems():
    flags = np.random.default_rng(3).random(10_000) < 0.3
    assert credit_mc.pair_diff_ci(flags, flags, 1.96)["se"] == 0.0


def test_row_fields():
    r = vr.row("t", "e", 10, 2.0, 1.0, "s")
    assert r["se_ratio"] == 2.0 and r["variance_reduction_factor"] == 4.0
