"""Dec 1 run: Phosphate 3 ramp, named capex cases, H1-26 re-anchor, pair-based CIs. Every new switch, when off,
must reproduce the earlier numbers exactly."""
import numpy as np
import pytest

from src import credit, credit_mc
from src.inputs import Assumptions


@pytest.fixture(scope="module")
def ctx():
    a = Assumptions()
    inp = credit.load_inputs(a)
    m = credit_mc.load_model(a)
    Z = credit_mc.make_draws_for(inp, m, n_paths=400)
    return a, inp, m, Z


# --- item 3: Phosphate 3 ramp -------------------------------------------------------------------------------

def test_ramp_off_is_default_and_identical(ctx):
    a, inp, m, Z = ctx
    assert m["vol_scale"] is None and m["step_dt"] is None
    P = credit_mc.simulate_prices(Z, m)
    legacy = (m["seg_ebitda"] + m["sens"] * (P - m["p0"])).sum(axis=2) - m["corporate"]
    np.testing.assert_array_equal(credit_mc.group_ebitda(P, m), legacy)


def test_ramp_adds_phosphate_volume_only(ctx):
    a, inp, m, Z = ctx
    on = credit_mc.load_model(a, ramp=True)
    P = credit_mc.simulate_prices(Z, m)
    diff = credit_mc.group_ebitda(P, on) - credit_mc.group_ebitda(P, m)
    i = credit_mc.COMMODITIES.index("dap")
    seg_ph = on["seg_ebitda"][i] + on["sens"][i] * (P[:, :, i] - on["p0"][i])
    np.testing.assert_allclose(diff, (on["vol_scale"][:, i] - 1) * seg_ph, rtol=0, atol=1e-9)
    others = [j for j in range(len(credit_mc.COMMODITIES)) if j != i]
    assert (on["vol_scale"][:, others] == 1).all()


def test_ramp_zero_before_first_production_year(ctx):
    a = ctx[0]
    years = credit_mc.model_years(a)
    s = credit_mc.p3_volume_scale(a)[:, credit_mc.COMMODITIES.index("dap")]
    start = int(a.num("p3_first_production_year"))
    assert (s[np.array(years) < start] == 1).all() and (s[np.array(years) >= start] > 1).all()


def test_ramp_rejects_output_before_start(ctx, tmp_path):
    a = ctx[0]
    bad = a.df.copy()
    bad.loc[bad.key == "p3_ramp_share", "value"] = "0.1,0.25,0.5,0.75,0.9"
    p = tmp_path / "a.csv"
    bad.to_csv(p, index=False)
    with pytest.raises(ValueError):
        credit_mc.p3_volume_scale(Assumptions(p))


def test_ramp_margin_at_flat_prices(ctx):
    """At FY25 prices the added EBITDA is ramp share x capacity x FY25 phosphate EBITDA per kt."""
    a, inp, _, _ = ctx
    on = credit_mc.load_model(a, ramp=True)
    p = np.broadcast_to(on["p0"], (1, len(inp["years"]), 3))
    added = credit_mc.group_ebitda(p, on)[0] - inp["ebitda"]
    share = np.array([float(v) for v in a.list("p3_ramp_share")])
    per_kt = a.num("phosphate_ebitda", "FY25") / a.num("dap_production_kmt", "FY25")
    np.testing.assert_allclose(added, share * a.num("p3_capacity_kmt") * per_kt, rtol=1e-9)


# --- plumbing for item 6: full-year steps reproduce the base exactly ---------------------------------------

def test_year_frac_of_ones_reproduces_waterfall(ctx):
    a, inp, m, Z = ctx
    E = credit_mc.group_ebitda(credit_mc.simulate_prices(Z, m), m)
    w0 = credit.waterfall(E, inp["capex_guidance"], inp)
    w1 = credit.waterfall(E, inp["capex_guidance"], {**inp, "year_frac": [1.0] * len(inp["years"])})
    for k in ("D", "interest", "tax", "fcf", "L"):
        np.testing.assert_allclose(w1[k], w0[k], rtol=1e-12)


def test_step_dt_of_ones_reproduces_prices(ctx):
    a, inp, m, Z = ctx
    m1 = {**m, "step_dt": [1.0] * len(inp["years"])}
    np.testing.assert_allclose(credit_mc.simulate_prices(Z, m1), credit_mc.simulate_prices(Z, m), rtol=1e-12)
