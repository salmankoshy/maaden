import numpy as np
import pytest

from src import credit, credit_mc
from src.draws import make_draws


@pytest.fixture(scope="module")
def setup():
    inp, model = credit.load_inputs(), credit_mc.load_model()
    Z, E = credit_mc.make_paths(inp, model)
    return inp, model, Z, E


def test_sigma_zero_reproduces_tier1_path_exactly(setup):
    inp, model, _, _ = setup
    _, E = credit_mc.make_paths(inp, model, n_paths=4, sigma=np.zeros(3))
    for capex in (inp["capex_guidance"], 9000.0):
        L = credit_mc.leverage_paths(E, capex, inp)
        det = credit.waterfall(inp["ebitda"], capex, inp)["L"]
        np.testing.assert_array_equal(L, np.broadcast_to(det, L.shape))


def test_simulated_correlation_matches_input(setup):
    inp, model, _, _ = setup
    Z = make_draws(100_000, len(inp["years"]), 3, seed=42)
    P = credit_mc.simulate_prices(Z, model)
    r = np.diff(np.log(np.concatenate([np.broadcast_to(model["p0"], (len(P), 1, 3)), P], axis=1)), axis=1)
    for t in range(r.shape[1]):
        got = np.corrcoef(r[:, t, :], rowvar=False)
        assert np.abs(got - model["corr"]).max() < 0.03


def test_antithetic_rows_exact_negatives(setup):
    _, _, Z, _ = setup
    n = len(Z) // 2
    np.testing.assert_array_equal(Z[n:], -Z[:n])


def test_breach_probability_non_decreasing_in_capex(setup):
    inp, model, _, E = setup
    table = credit_mc.capex_table(E, inp, model)
    assert len(table) == 25
    for k in inp["thresholds"]:
        for m in ("end_2030", "any_year"):
            p = [r[k][m]["p"] for r in table]
            assert (np.diff(p) >= 0).all(), (k, m)


def test_pair_mean_ci_narrower_than_iid(setup):
    inp, model, _, E = setup
    for x in inp["thresholds"].values():
        flags = (credit_mc.leverage_paths(E, inp["capex_guidance"], inp) > x).any(axis=1)
        assert credit_mc.pair_ci(flags, model["z"])["se"] < credit_mc.iid_se(flags)


def test_ci_formula():
    flags = np.array([1, 0, 1, 1, 0, 0, 0, 1], dtype=float)
    pairs = 0.5 * (flags[:4] + flags[4:])
    ci = credit_mc.pair_ci(flags, 1.96)
    assert ci["p"] == pytest.approx(pairs.mean())
    h = 1.96 * pairs.std(ddof=1) / np.sqrt(4)
    assert ci["lo"] == pytest.approx(max(pairs.mean() - h, 0)) and ci["hi"] == pytest.approx(min(pairs.mean() + h, 1))


def test_nonpositive_ebitda_counts_as_breach(setup):
    inp, model, _, _ = setup
    L = credit_mc.leverage_paths(np.full((4, 5), -1.0), 0.0, inp)
    assert credit_mc.pair_ci((L > 1e9).any(axis=1), model["z"])["p"] == 1.0


def test_ebitda_formula_by_hand(setup):
    _, model, _, _ = setup
    P = (model["p0"] * np.array([1.1, 1.0, 1.0]))[None, None, :]
    fy25 = model["seg_ebitda"].sum() - model["corporate"]
    # Al: 999 kmt x 1000 x 3.75 x (2693 / FY25 Pink Sheet) x 10% of Pink Sheet / 1e6
    assert credit_mc.group_ebitda(P, model)[0, 0] == pytest.approx(fy25 + 999e3 * 3.75 * 2693 * 0.1 / 1e6, rel=1e-12)


def test_capex_grid_and_guidance_on_grid(setup):
    inp, model, _, _ = setup
    assert model["capex_grid"][0] == 10000 and model["capex_grid"][-1] == 22000
    assert inp["capex_guidance"] in model["capex_grid"]
    assert model["seed"] == 42 and model["n_paths"] == 10000


def test_funding_gap_probability_non_decreasing_in_capex(setup):
    inp, model, _, E = setup
    p = [r["funding_gap"]["p"] for r in credit_mc.capex_table(E, inp, model)]
    assert (np.diff(p) >= 0).all()


def test_funding_gap_flag_matches_path_rule(setup):
    inp, model, _, E = setup
    D = credit.waterfall(E, inp["capex_guidance"], inp)["D"]
    want = ((D[:, 1:] - D[:, [0]]) > credit.metrics(inp)["liquidity"]).any(axis=1)
    np.testing.assert_array_equal(credit.funding_gap(D, inp)["gap"], want)
