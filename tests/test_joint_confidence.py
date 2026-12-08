"""Joint confidence and the B14 qualifiers (decisions 70, 71): Bonferroni families, pooled 1M runs, pathwise monotone
breach (why the frontier needs no multiplicity correction), segment EBITDA floor, fit-window switch."""
import json
from pathlib import Path

import numpy as np
import pytest
from scipy.stats import norm

from src import credit, credit_mc, joint_ci
from src.inputs import Assumptions

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def a():
    return Assumptions()


@pytest.fixture(scope="module")
def c():
    return json.loads((ROOT / "results" / "credit.json").read_text(encoding="utf-8"))


def test_bonferroni_one_interval_is_marginal():
    f = joint_ci.bonferroni([{"diff": 0.01, "se": 0.004}], 0.05)
    assert f["z_joint"] == pytest.approx(f["z_marginal"])
    assert f["rows"][0]["excludes_zero_joint"] == f["rows"][0]["excludes_zero_marginal"]


def test_bonferroni_widens_with_family_size():
    rows = [{"diff": 0.01, "se": 0.004} for _ in range(15)]
    f = joint_ci.bonferroni(rows, 0.05)
    assert f["z_joint"] == pytest.approx(norm.ppf(1 - 0.05 / 30))
    r = f["rows"][0]
    assert r["excludes_zero_marginal"] and not r["excludes_zero_joint"]  # 2.5 se: in at 1.96, out at 2.94


def test_pooled_equal_runs_halves_variance():
    run = {"x": {"p": 0.05, "se": 0.0002, "n": 1000}}
    p = joint_ci.pooled([run, run], 1.96, "x")
    assert p["p"] == pytest.approx(0.05) and p["se"] == pytest.approx(0.0002 / np.sqrt(2)) and p["n"] == 2000


def test_breach_is_pathwise_monotone_in_capex(a):
    """Higher constant capex never lowers leverage on a path, so the estimated breach curve is monotone and the
    frontier is decided by the single interval at s*: no multiplicity correction is needed for the grid search."""
    inp = credit.load_inputs(a)
    m = credit_mc.load_model(a, beta=1.0)
    _, E = credit_mc.make_paths(inp, m, n_paths=2000)
    x = inp["thresholds"]["high"]
    prev = None
    for cap in m["capex_grid"][::4]:
        f = (credit.waterfall(E, cap, inp)["L"] > x).any(axis=1)
        if prev is not None:
            assert not (prev & ~f).any()
        prev = f


def test_segment_floor_only_raises_ebitda(a):
    m = credit_mc.load_model(a, beta=1.0)
    inp = credit.load_inputs(a)
    Z = credit_mc.make_draws_for(inp, m, n_paths=2000)
    P = credit_mc.simulate_prices(Z, m)
    E0, E1 = credit_mc.group_ebitda(P, m), credit_mc.group_ebitda(P, m, a.num("sens_seg_ebitda_floor"))
    assert (E1 >= E0).all() and (E1 > E0).any()
    assert np.array_equal(E0, credit_mc.group_ebitda(P, m, None))


def test_fit_window_switch_changes_sigma_only_when_given(a):
    base, same = credit_mc.load_model(a), credit_mc.load_model(a, fit_start=a.str("price_fit_start"))
    alt = credit_mc.load_model(a, fit_start=a.str("sens_fit_start_alt"))
    assert np.allclose(base["sigma"], same["sigma"]) and not np.allclose(base["sigma"], alt["sigma"])


def test_results_families_and_pooled_estimate(c):
    j = c["joint_confidence"]
    assert j["policy_table"]["m"] == 15 and j["policy_table"]["z_joint"] > j["policy_table"]["z_marginal"]
    for r in j["policy_table"]["rows"]:
        assert r["lo_joint"] <= r["lo"] and r["hi_joint"] >= r["hi"]
    pool = j["zero_capex_beta_1_pooled_1m"]["constant_rate"]
    runs = c["overnight"]["q12_optimize"]["zero_capex_no_policy_large_sample"]
    assert pool["p"] == pytest.approx(np.mean([r["constant_rate"]["p"] for r in runs]))
    assert pool["lo"] > j["zero_capex_beta_1_pooled_1m"]["limit"]  # statistically above 5%, by under 0.1 point
    assert pool["gap_to_limit_pts"] < 0.1


def test_upper_bound_is_monotone_below_half(c):
    """With p-hat and its se both non-decreasing in capex while p < 0.5, the UCB is monotone, so a wrong frontier
    needs the single interval at the first infeasible capex to miss: one-sided error at most 2.5% (decisions 70)."""
    for b, blk in c["passthrough"]["by_beta"].items():
        # zero-hit rows carry the rule-of-three bound (0.06%), far below any limit, so they are excluded
        rows = [r for r in blk["capex_grid"]["high"] if 0 < r["p"] < 0.5]
        assert all(r2["hi"] >= r1["hi"] - 1e-12 for r1, r2 in zip(rows, rows[1:])), b
