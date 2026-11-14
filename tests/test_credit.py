import numpy as np
import pytest

from src import credit


@pytest.fixture(scope="module")
def inp():
    return credit.load_inputs()


def test_net_debt_and_leverage(inp):
    m = credit.metrics(inp)
    assert m["net_debt"] == pytest.approx(21626.45, abs=1e-6)
    assert m["leverage"] == pytest.approx(1.338, abs=0.001)
    assert m["net_debt_incl_leases"] == pytest.approx(21626.45 + 1414.85, abs=1e-6)


def test_cushions(inp):
    c = credit.metrics(inp)["ebitda_cushion"]
    assert c["low"] == pytest.approx(0.4647, abs=0.0001)
    assert c["high"] == pytest.approx(0.5539, abs=0.0001)


def test_cover_and_liquidity(inp):
    m = credit.metrics(inp)
    assert m["interest_cover_borrowings"] == pytest.approx(8.756, abs=0.001)
    assert m["liquidity"] == pytest.approx(25252.97, abs=1e-6)


def test_rate_sensitivity(inp):
    m = credit.metrics(inp)
    # Note 46.1.2 p.192: variable-rate borrowings 22,885.19 of principal 32,528.83 (sukuk and SIDF fixed)
    assert round(m["floating_share"], 4) == 0.7035
    assert m["floating_share"] * inp["principal"] == pytest.approx(22885.19, abs=0.05)
    assert m["rate_shock_cost"] == pytest.approx(228.85, abs=0.1)


def test_maturity_profile(inp):
    t = credit.maturity_table(inp)
    assert sum(r["principal"] for r in t) == pytest.approx(inp["principal"], abs=1e-6)
    assert round(next(r for r in t if r["year"] == "2030")["share"], 4) == 0.2343


def test_placeholders_not_read(inp):
    """No credit input may come from a PLACEHOLDER row."""
    from src.inputs import Assumptions
    used = Assumptions()
    bad = used.df[used.df.source.str.contains("PLACEHOLDER")]
    assert set(bad.key) == {"capex_ladder_base_annual", "pi_expected_inflation", "cash_floor_c_min",
                            "repay_share_phi"}
    src = open(credit.__file__, encoding="utf-8").read()
    assert not any(k in src for k in bad.key)


def test_waterfall_first_year_by_hand(inp):
    capex = inp["capex_guidance"]
    w = credit.waterfall(inp["ebitda"], capex, inp)
    interest = inp["r"] * inp["borrowings"]
    tax = inp["tau"] * (inp["ebitda"] - inp["da"] - interest)
    fcf = inp["ebitda"] - interest - tax - capex - inp["nci"]
    assert w["D"][1] == pytest.approx(inp["borrowings"] - fcf, rel=1e-12)
    assert w["L"][0] == pytest.approx((w["D"][1] - inp["cash"] - inp["time_deposits"]) / inp["ebitda"], rel=1e-12)


def test_tax_floor_at_zero(inp):
    w = credit.waterfall(inp["da"] * 0.5, 0.0, inp)
    assert (w["tax"] == 0).all()


@pytest.mark.parametrize("mult,x,want", [("flat", "high", 17113), ("minus10", "high", 14855),
                                         ("minus20", "high", 12596), ("flat", "low", 15639)])
def test_breakeven_targets(inp, mult, x, want):
    b = credit.breakeven(inp, inp["multipliers"][mult], inp["thresholds"][x])
    assert b["capex"] == pytest.approx(want, abs=5)
    assert b["L_path"][-1] >= inp["thresholds"][x]


def test_rate_shock_breakevens(inp):
    m, x = inp["multipliers"]["flat"], inp["thresholds"]["high"]
    base = credit.breakeven(inp, m, x)["capex"]
    all_debt = credit.breakeven(inp, m, x, credit.shocked_rate(inp, "all"))["capex"]
    floating = credit.breakeven(inp, m, x, credit.shocked_rate(inp, "floating"))["capex"]
    assert all_debt == pytest.approx(16755, abs=5)
    assert all_debt < floating < base


def test_zero_capex_debt_non_increasing(inp):
    w = credit.waterfall(inp["ebitda"], 0.0, inp)
    assert (w["fcf"] > 0).all()
    assert (np.diff(w["D"]) <= 0).all()


def test_leverage_monotone_in_capex(inp):
    capex = np.linspace(*inp["search"][:2], 200)
    L = [credit.waterfall(inp["ebitda"], c, inp)["L"][-1] for c in capex]
    assert (np.diff(L) > 0).all()


def test_first_breach_year_is_in_horizon(inp):
    for r in credit.breakeven_table(inp):
        assert r["first_breach_year"] in inp["years"]


def test_nonpositive_ebitda_is_infinite_leverage(inp):
    assert np.isinf(credit.waterfall(0.0, 0.0, inp)["L"]).all()


def test_results_file_matches_code():
    import json
    from pathlib import Path
    r = json.loads((Path(credit.__file__).resolve().parents[1] / "results" / "credit.json").read_text())
    assert r["metrics"]["net_debt"] == pytest.approx(21626.45, abs=1e-6)
    assert len(r["breakeven"]) == 6
    assert len(r["maturities"]) == 6
    assert len(r["git_hash"]) == 40


@pytest.mark.parametrize("mult", ["flat", "minus10", "minus20"])
def test_no_funding_gap_at_zero_capex(inp, mult):
    w = credit.waterfall(inp["multipliers"][mult] * inp["ebitda"], 0.0, inp)
    assert not credit.funding_gap(w["D"], inp)["gap"]


def test_funding_gap_breakeven_definition(inp):
    for r in credit.funding_gap_table(inp):
        E = r["multiplier"] * inp["ebitda"]
        tol = inp["search"][2]
        assert credit.funding_gap(credit.waterfall(E, r["capex"], inp)["D"], inp)["gap"]
        assert not credit.funding_gap(credit.waterfall(E, r["capex"] - 2 * tol, inp)["D"], inp)["gap"]
        assert r["first_gap_year"] in inp["years"]


def test_funding_gap_flag_does_not_change_debt_path(inp):
    w = credit.waterfall(inp["ebitda"], 50000.0, inp)
    before = w["D"].copy()
    assert credit.funding_gap(w["D"], inp)["gap"]
    np.testing.assert_array_equal(before, w["D"])


def test_interview_qa_generated_from_results():
    import json
    import re
    import sys
    from pathlib import Path
    root = Path(credit.__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    import build_interview_qa as qa
    c = json.loads((root / "results" / "credit.json").read_text())
    items = qa.qa_items(c)
    assert len(items) == 31
    assert all(len(i) == 4 and all(i) for i in items)
    text = " ".join(i[1] for i in items)
    assert "no interest rate swaps" in text.lower() or "none were held" in text  # Note 46.1.2, was NOT_FILLED
    assert any("Note 46.1.2" in i[3] for i in items)
    for phrase in ("management ceiling", "sukuk", "refinanced", "Baa1", "swap"):
        assert phrase in text
    assert re.search(r"\bcovenant\b", text)


def test_draft_report_sections_and_marking():
    import json
    import sys
    from pathlib import Path
    root = Path(credit.__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    import re
    import build_draft_report as dr
    t = dr.text(json.loads((root / "results" / "credit.json").read_text()),
                json.loads((root / "results" / "results.json").read_text()))
    heads = ["Problem and motivation", "Analytic methods", "Simulation algorithms", "Primary results and impact", "Further work"]
    assert [h[3:] for h in t.splitlines() if h.startswith("## ")] == heads
    assert "DRAFT" in t.splitlines()[0]
    c = json.loads((root / "results" / "credit.json").read_text())
    paths = re.findall(r"\[`([^`]+)`\]", t + dr.slides(c))
    assert len(paths) >= 60
    from src.inputs import Assumptions
    a = Assumptions()
    for p in paths:
        if p.startswith("assumptions.csv: "):
            for key, period in re.findall(r"(\w+) \(([^)]+)\)", p):
                a.num(key, period)
        else:
            dr.resolve(c, p)  # every cited number points at a real key
    assert 8 <= dr.slides(c).count("## ") <= 10
    for p in re.findall(r"`([^`]+)`", dr.slides(c).split("## 1.")[1]):
        if p.startswith(("passthrough", "overnight", "metrics", "breakeven")):
            dr.resolve(c, p)  # slide support keys resolve too

