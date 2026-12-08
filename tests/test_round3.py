"""Round-3 review fixes: nested grid/100k samples and the Poisson outage-rate interval (decision 72)."""
import json
from pathlib import Path

import pytest
from scipy.stats import chi2

from src import disruption

ROOT = Path(__file__).resolve().parents[1]
CREDIT = json.loads((ROOT / "results" / "credit.json").read_text(encoding="utf-8"))


def test_grid_is_nested_in_100k_run():
    g = CREDIT["passthrough"]["grid_vs_100k"]
    assert g["nested"] is True
    assert g["n_small"] == 10_000 and g["n_big"] == 100_000


def test_report_cases_agree_between_blocks():
    rows = CREDIT["passthrough"]["grid_vs_100k"]["rows"]
    base = [r for r in rows if r["case"] != "filing"]
    assert base and all(abs(r["z"]) < 2 for r in base)
    for r in rows:  # the 100k estimate is the pair-weighted mix of the two blocks
        assert r["p_big"] == pytest.approx(0.1 * r["p_small"] + 0.9 * r["p_rest"], abs=0.02)


def test_poisson_rate_ci_matches_garwood():
    ci = disruption.poisson_rate_ci(3, 45, 0.95)
    assert ci["rate"] == pytest.approx(3 / 45)
    assert ci["lo"] == pytest.approx(chi2.ppf(0.025, 6) / 90)
    assert ci["hi"] == pytest.approx(chi2.ppf(0.975, 8) / 90)
    assert ci["lo"] < ci["rate"] < ci["hi"]
    assert disruption.poisson_rate_ci(0, 10, 0.95)["lo"] == 0.0


def test_outage_rate_in_credit_json_matches_history_input():
    o = CREDIT["outage_rate_history"]
    assert o["rate"] == pytest.approx(0.0667, abs=1e-4)
    assert o["lo"] == pytest.approx(0.0137, abs=1e-3) and o["hi"] == pytest.approx(0.1948, abs=1e-3)
