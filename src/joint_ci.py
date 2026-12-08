"""Joint confidence for families of intervals read together (Lecture 13 slide 28, Lecture 14 slide 10).

Bonferroni: m intervals each at level 1 - alpha/m hold jointly with probability at least 1 - alpha. Every input
interval is a normal interval on antithetic pair means, so the joint interval is estimate +/- z_(1 - alpha/(2m)) x se.
Also pools the two independent 1M-path zero-capex runs (decisions 70)."""
import numpy as np
from scipy.stats import norm


def bonferroni(rows, alpha, value="diff"):
    """rows: dicts with label, value field and se. Adds joint bounds and whether marginal and joint intervals exclude 0."""
    m = len(rows)
    z_m = float(norm.ppf(1 - alpha / 2))
    z_j = float(norm.ppf(1 - alpha / (2 * m)))
    out = []
    for r in rows:
        v, se = r[value], r["se"]
        lo, hi = v - z_j * se, v + z_j * se
        out.append({**r, "lo_joint": lo, "hi_joint": hi, "excludes_zero_marginal": bool(abs(v) > z_m * se),
                    "excludes_zero_joint": bool(lo > 0 or hi < 0)})
    return {"m": m, "alpha": alpha, "z_marginal": z_m, "z_joint": z_j, "rows": out}


def _find(rows, **match):
    hits = [r for r in rows if all(r.get(k) == v for k, v in match.items())]
    if len(hits) != 1:
        raise KeyError(f"{match}: {len(hits)} matches")
    return hits[0]


def _ov(o, name, b):
    return o[name] if b == "1.00" else o[f"{name}__beta{b}"]


def policy_family(o, betas, capex_policy, capex_collar, a):
    """The section 6.4 table: deferral, collar, swap and the two outage rows at each pass-through."""
    trig, frac, roic = a.num("joint_defer_trigger"), a.num("joint_defer_fraction"), a.num("on_opt_roic")
    ratio, swap = a.num("joint_collar_ratio"), a.num("joint_swap_share")
    lam, months, cut = a.num("joint_outage_lambda_stress"), a.num("joint_outage_mean_months"), a.num("joint_outage_haircut")
    rows = []
    for b in betas:
        q9 = _find(_ov(o, "q9_deferral", b)["rows"], capex=capex_policy, trigger=trig, defer=frac, roic=roic)
        q7 = _find(_ov(o, "q7_collar", b)["gbm"]["rows"], capex=capex_collar, ratio=ratio)
        q11 = _find(_ov(o, "q11_rates", b)["rows"], capex=capex_policy, swap_share=swap)["vs_unswapped"]
        q10 = _ov(o, "q10_disruption", b)
        hist = _find(q10["history_rows"], capex=capex_policy, mean_months=months, haircut=cut)
        stress = _find(q10["rows"], capex=capex_policy, mean_months=months, haircut=cut, law="exponential", **{"lambda": lam})
        for label, r in (("defer", q9), ("collar", q7), ("swap", q11), ("outage_history", hist), ("outage_stress", stress)):
            rows.append({"beta": b, "policy": label, "diff": r["diff"], "se": r["se"], "lo": r["lo"], "hi": r["hi"]})
    return rows


def level_family(pt, betas):
    """The section 6.2 named-capex table (any-year breach at the high threshold), ramp off."""
    rows = []
    for b in betas:
        for case, r in pt["named_capex"]["by_beta"][b]["ramp_off"].items():
            if isinstance(r, dict) and "any_year_high" in r and case != "zero":
                h = r["any_year_high"]
                rows.append({"beta": b, "case": case, "p": h["p"], "se": h["se"], "lo": h["lo"], "hi": h["hi"]})
    return rows


def pooled(runs, z, field):
    """Pool independent runs of equal size: mean of p, se = sqrt(sum se^2) / k."""
    ps = np.array([r[field]["p"] for r in runs])
    ses = np.array([r[field]["se"] for r in runs])
    p, se = float(ps.mean()), float(np.sqrt((ses ** 2).sum()) / len(runs))
    return {"p": p, "se": se, "lo": p - z * se, "hi": p + z * se, "n": int(sum(r[field]["n"] for r in runs))}


def results(out, a):
    alpha = 1 - a.num("ci_level")
    z = a.num("credit_mc_ci_z")
    o, pt = out["overnight"], out["passthrough"]
    betas = [f"{b:.2f}" for b in pt["report"]]
    g = out["base"]["capex_guidance_2026"]
    pol = bonferroni(policy_family(o, betas, a.num("joint_policy_capex"), g, a), alpha)
    lev = bonferroni(level_family(pt, betas), alpha, value="p")
    runs = o["q12_optimize"]["zero_capex_no_policy_large_sample"]
    limit = a.num("on_opt_limit")
    pool = {f: pooled(runs, z, f) for f in ("constant_rate", "vasicek")}
    for v in pool.values():
        v["gap_to_limit_pts"] = 100 * (v["p"] - limit)
    return {
        "note": "Bonferroni over each family of intervals read together; frontier needs no correction (decisions 70)",
        "policy_table": pol,
        "named_capex_levels": lev,
        "zero_capex_beta_1_pooled_1m": {"limit": limit, **pool},
    }
