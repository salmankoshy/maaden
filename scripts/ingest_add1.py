"""Append source/maaden_extracted_inputs_add1.csv and the credit-core ANALYST settings to inputs/assumptions.csv.

Existing rows are never touched. Values are copied as strings. Stops (non-zero exit) if a check fails or if the
rows are already there. Run scripts/ingest_extracted.py first if assumptions.csv is ever rebuilt from scratch.
"""
import csv
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "source" / "maaden_extracted_inputs_add1.csv"
ASSUMP = ROOT / "inputs" / "assumptions.csv"
RETRIEVED = "2026-11-04"
N_ADD1 = 97

# key, value, unit, period, note. Scenario settings: analyst choices, not filing data.
ANALYST_PARAMS = [
    ("credit_ebitda_multiplier", "1.0", "x", "flat", "Scenario: FY25 group EBITDA held flat"),
    ("credit_ebitda_multiplier", "0.9", "x", "minus10", "Scenario: FY25 group EBITDA x0.9, held flat"),
    ("credit_ebitda_multiplier", "0.8", "x", "minus20", "Scenario: FY25 group EBITDA x0.8, held flat"),
    ("credit_threshold", "2.5", "x", "low", "Inside company 2-3x target range; not a covenant"),
    ("credit_threshold", "3.0", "x", "high", "Top of company 2-3x target range; management ceiling, not a covenant"),
    ("credit_rate_shock_bp", "100", "bp", "", "Rate sensitivity"),
    ("credit_first_year", "2026", "year", "", "First waterfall year (from 31-Dec-25)"),
    ("credit_last_year", "2030", "year", "", "Last waterfall year"),
    ("credit_capex_search_low", "0", "SAR m", "", "Bisection lower bound"),
    ("credit_capex_search_high", "60000", "SAR m", "", "Bisection upper bound"),
    ("credit_capex_search_tol", "0.01", "SAR m", "", "Bisection stopping width"),
    ("credit_chart_capex_low", "8000", "SAR m", "", "Breakeven chart x-axis start"),
    ("credit_chart_capex_high", "25000", "SAR m", "", "Breakeven chart x-axis end"),
    ("credit_chart_capex_step", "250", "SAR m", "", "Breakeven chart x-axis step"),
    ("credit_mc_capex_low", "10000", "SAR m", "", "Tier 2 capex grid start"),
    ("credit_mc_capex_high", "22000", "SAR m", "", "Tier 2 capex grid end"),
    ("credit_mc_capex_step", "500", "SAR m", "", "Tier 2 capex grid step"),
    ("credit_mc_curve_x_low", "2", "x", "", "Tier 2 breach curve start"),
    ("credit_mc_curve_x_high", "5", "x", "", "Tier 2 breach curve end"),
    ("credit_mc_curve_x_step", "0.05", "x", "", "Tier 2 breach curve step"),
    ("credit_mc_ci_z", "1.96", "", "", "Normal quantile for 95% CI on antithetic pair means"),
    ("credit_oa_pilot_n", "100", "paths", "", "Output analysis pilot size"),
    ("credit_oa_abs_error", "0.005", "probability", "", "Target absolute half-width"),
    ("credit_oa_rel_error", "0.10", "ratio", "", "Target half-width relative to p"),
    ("credit_oa_compare_capex", "17000", "SAR m", "", "Second capex level for the CRN paired difference"),
    ("credit_oa_second_seed", "43", "", "", "Independent stream for the CRN comparison"),
    ("credit_oa_replication_n", "1000,2000,5000,10000,20000,50000", "paths", "", "Replication curve sample sizes"),
    ("credit_reg_cap_x", "20", "x", "", "Cap on L_2030 in the second regression fit; infinite L set to the cap"),
    ("credit_mc_ebitda_percentiles", "5,50,95", "", "", "Percentiles of simulated group EBITDA reported per year"),
    ("on_capex_low", "0", "SAR m", "", "Overnight items: capex grid start; includes zero so low-capex tails are visible"),
    ("on_capex_high", "22000", "SAR m", "", "Overnight items: capex grid end"),
    ("on_capex_step", "500", "SAR m", "", "Overnight items: capex grid step"),
    ("on_tail_q", "0.95", "", "", "Tail level for VaR and ES; CFaR uses 1 - q"),
    ("on_tail_n_boot", "200", "", "", "Pair bootstrap draws for the ES CI"),
    ("on_tail_cap_x", "20", "x", "", "Cap on L_2030 for finite ES; infinite L set to the cap"),
    ("on_tail_tol", "0.00001", "", "", "Reverse stress bisection width"),
    ("on_corp_quarters", "Q2-25,Q3-25,Q4-25,Q1-26,Q2-26", "", "", "Quarters with a corporate gap row, for resampling"),
    ("on_quarters_per_year", "4", "", "", "Unit: quarters summed into one annual gap"),
    ("on_is_pilot_n", "20000", "paths", "", "Cross-entropy pilot size"),
    ("on_is_n", "200000", "paths", "", "IS and crude sample size"),
    ("on_is_capex_high", "4000", "SAR m", "", "IS capex grid top; lowest-probability end of the capex grid"),
    ("on_is_x_alt", "5", "x", "", "Higher level at which crude p < 5% at zero capex"),
    ("on_ou_n_boot", "1000", "", "", "Bootstrap draws for the half-life CI"),
    ("on_ci_tail", "0.025", "", "", "Lower tail for percentile CIs (95%)"),
    ("on_bt_start", "1990-01-01", "date", "", "Backtest data start; first origin is 10 years later, after the gold fixed-price era"),
    ("on_bt_window_months", "120", "months", "", "Trailing fit window"),
    ("on_bt_horizon", "12", "months", "", "Forecast horizon"),
    ("on_bt_n_sims", "2000", "draws", "", "Simulation draws per forecast; the same draws for every origin"),
    ("on_bt_low", "0.05", "", "", "Band lower quantile"),
    ("on_bt_high", "0.95", "", "", "Band upper quantile"),
    ("on_bt_stress_fit_end", "2019-12-01", "date", "", "Last month used for the 2020-22 fit"),
    ("on_bt_stress_end", "2022-12-01", "date", "", "Last month of the 2020-22 window"),
    ("on_bt_recent_start", "2010-01-01", "date", "", "Sub-sample start for coverage"),
    ("on_collar_floor", "0.9", "", "", "Put strike as a share of F"),
    ("on_collar_tenor_years", "1", "years", "", "Collar tenor; rolled annually"),
    ("on_collar_ratios", "0,0.25,0.5,0.75", "", "", "Hedge ratios of aluminium production"),
    ("on_asian_months", "12", "", "", "Asian monitoring dates"),
    ("on_asian_price_n", "200000", "paths", "", "Asian pricing MC paths"),
    ("on_asian_strike_n", "50000", "paths", "", "Frozen draws for the Asian zero-cost strike"),
    ("on_policy_capex_step", "2000", "SAR m", "", "Capex grid step for policy items, coarser than the 500 of the single-policy items"),
    ("on_defer_triggers", "2,2.25,2.5", "x", "", "Deferral triggers; grid, not a forecast"),
    ("on_defer_fractions", "0.2,0.3,0.5", "", "", "Deferred share of planned capex; grid, not a forecast"),
    ("on_defer_roics", "0,0.05,0.1,0.15", "", "", "Return on deferred capex; grid, not a forecast"),
    ("on_defer_lag_years", "2", "years", "", "Deferred capex would have earned from this many years after planned spend"),
    ("on_dis_lambdas", "0,0.1,0.25,0.5", "per year", "", "Outage rate; scenario grid"),
    ("on_dis_means", "1,3,6", "months", "", "Mean outage duration; scenario grid"),
    ("on_dis_haircuts", "0.25,0.5", "", "", "Share of volume lost during an outage; scenario grid"),
    ("on_dis_laws", "exponential,triangular", "", "", "Duration laws"),
    ("on_dis_max_events", "30", "", "", "Events pre-drawn per path; a test confirms this is enough at the largest lambda"),
    ("on_vas_start_date", "2018-04-01", "date", "", "First full SOFR month"),
    ("on_vas_end_date", "2026-10-01", "date", "", "Last full month; November 2026 is a partial month"),
    ("on_vas_start_month", "2025-12-01", "date", "", "Rate state at the 31-Dec-25 balance date"),
    ("on_vas_percent_units", "100", "", "", "FRED quotes rates in percent"),
    ("on_vas_swap_shares", "0,0.25,0.5", "", "", "Share of floating debt swapped to fixed"),
    ("on_vas_swap_tenor", "5", "years", "", "Swap tenor"),
    ("on_opt_n_paths", "100000", "paths", "", "Paths for policy selection and the frontier; more than Tier 2 because the limit is in the tail"),
    ("on_opt_hedges", "0,0.5,0.75", "", "", "Config grid: hedge ratio"),
    ("on_opt_triggers", "none,2.25,2", "x", "", "Config grid: deferral trigger, matched by position with fraction"),
    ("on_opt_fractions", "0,0.3,0.5", "", "", "Config grid: deferred fraction, matched by position with trigger"),
    ("on_opt_swaps", "0,0.5", "", "", "Config grid: swap share"),
    ("on_opt_roic", "0.1", "", "", "Return on deferred capex in the search; mid-grid assumption"),
    ("on_opt_limit", "0.05", "", "", "Queue constraint on P(max L > 3.0)"),
    ("on_opt_limits_sensitivity", "0.05,0.1", "", "", "Frontier limits; 5% is the constraint, 10% is shown for comparison"),
    ("on_opt_alpha", "0.05", "", "", "Selection error"),
    ("on_opt_delta_pts", "1", "pts", "", "Practical significance: 1 percentage point of breach, or 1 percent of FY25 EBITDA a year of cost"),
    ("on_opt_points_per_unit", "100", "", "", "Percent per unit"),
    ("on_opt_subset_n0", "10", "reps", "", "First-stage reps for subset selection"),
    ("on_opt_subset_step", "10", "reps", "", "Reps added per stage"),
    ("on_opt_subset_max", "2000", "reps", "", "Cap on subset reps"),
    ("on_opt_kn_n0_cost", "50", "reps", "", "KN first stage for cost outputs"),
    ("on_opt_kn_n0_breach", "1000", "reps", "", "KN first stage for breach flags: a small sample can show zero variance for a rare event"),
    ("on_opt_tol", "25", "SAR m", "", "Bisection tolerance for the frontier"),
    ("on_opt_edge_n_paths", "1000000", "paths", "", "Large-sample check of no-policy breach at zero capex, which sits on the 5% limit"),
    ("on_opt_edge_runs", "2", "", "", "Independent large-sample runs"),
    ("on_vr_n_paths", "100000", "paths", "", "Equal n for the antithetic and CRN rows of the variance-reduction table"),
    ("on_vr_capex", "0,8000,15500", "SAR m", "", "Capex points for the variance-reduction table; grid points, not a forecast"),
]


def rows_for(key, rows):
    return [r for r in rows if r["key"] == key]


def checks(rows):
    """Stop-the-run checks on add1, in exact decimal arithmetic."""
    mat = sum(Decimal(r["value"]) for r in rows_for("debt_maturity_principal", rows))
    one = lambda k: rows_for(k, rows)[0]["value"]
    out = [
        ("rows", len(rows), N_ADD1),
        ("maturity sum", mat, Decimal("32528.83")),
        ("tau_eff", Decimal(one("tau_eff")), Decimal("0.1498")),
        ("effective_interest_rate", Decimal(one("effective_interest_rate")), Decimal("0.0538")),
        ("fixed_rate_share", Decimal(one("fixed_rate_share")), Decimal("0.1741")),
    ]
    failed = [c for c in out if c[1] != c[2]]
    for name, got, want in out:
        print(f"  {'ok ' if got == want else 'FAIL'} {name}: {got} (expected {want})")
    return not failed


def main():
    add1 = list(csv.DictReader(open(SRC, encoding="utf-8", newline="")))
    if not checks(add1):
        sys.exit("add1 checks failed; nothing written")
    with open(ASSUMP, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        cols, existing = reader.fieldnames, list(reader)
    have = {(r["key"], r["period"]) for r in existing}
    new_keys = {(r["key"], r["period"]) for r in add1} | {(p[0], p[3]) for p in ANALYST_PARAMS}
    if have & new_keys:
        sys.exit(f"already ingested, nothing written: {sorted(have & new_keys)[:3]}")
    with open(ASSUMP, "a", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writerows({c: r[c] for c in cols} for r in add1)
        for key, value, unit, period, note in ANALYST_PARAMS:
            w.writerow({"key": key, "value": value, "unit": unit, "period": period, "source": "ANALYST",
                        "page": "", "date_retrieved": RETRIEVED, "source_url": "", "note": note})
    print(f"appended {len(add1)} add1 rows + {len(ANALYST_PARAMS)} ANALYST rows")


if __name__ == "__main__":
    main()
