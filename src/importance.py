"""Importance sampling for breach probabilities: mean shift of the standard normals, weighted by the likelihood ratio."""
import numpy as np

from src import credit, credit_mc


def likelihood_ratio(Z, mu):
    """dP/dQ for Z ~ N(mu, I) under Q and N(0, I) under P: exp(-mu.Z + |mu|^2 / 2), per path. Z: (n, ...)."""
    axes = tuple(range(1, Z.ndim))
    return np.exp(-(Z * mu).sum(axis=axes) + 0.5 * (mu**2).sum())


def breach(Z, capex, inp, model, x):
    E = credit_mc.group_ebitda(credit_mc.simulate_prices(Z, model), model)
    return (credit.waterfall(E, capex, inp)["L"] > x).any(axis=1)


def max_leverage(Z, capex, inp, model):
    E = credit_mc.group_ebitda(credit_mc.simulate_prices(Z, model), model)
    return credit.waterfall(E, capex, inp)["L"].max(axis=1)


def shift_from_pilot(capex, inp, model, x, n_pilot, rng, rho=None, max_iter=None):
    """Cross-entropy mean shift for a Gaussian family (Rubinstein and Kroese, multi-level CE).
    One step when the pilot already has breaches: mu = mean standard normal among breaching paths (the CE minimizer
    for the zero-variance density). If it has none and rho is given, raise the level gradually: each round samples
    N(mu, I), sets the level to min(x, (1 - rho) quantile of max L), and updates mu to the likelihood-ratio-weighted
    mean of Z over paths at or above the level. Stops when the level reaches x. Returns zeros (crude MC) if it
    never gets there."""
    shape = (n_pilot, len(inp["years"]), len(credit_mc.COMMODITIES))
    mu = np.zeros(shape[1:])
    Z = rng.standard_normal(shape)
    flags = breach(Z, capex, inp, model, x)
    if flags.any() or rho is None:
        return Z[flags].mean(axis=0) if flags.any() else mu
    for _ in range(int(max_iter)):
        s = max_leverage(Z, capex, inp, model)
        level = min(x, float(np.quantile(s, 1 - rho)))
        elite = s >= level
        w = likelihood_ratio(Z[elite], mu)
        mu = (w[:, None, None] * Z[elite]).sum(axis=0) / w.sum()
        if level >= x:
            return mu
        Z = rng.standard_normal(shape) + mu
    return np.zeros(shape[1:])


def estimate(capex, inp, model, x, mu, n, rng, z):
    """IS estimate of P(max L > x) with iid paths. Returns the estimate, SE, CI, and diagnostics."""
    Z = rng.standard_normal((n, len(inp["years"]), len(credit_mc.COMMODITIES))) + mu
    w = likelihood_ratio(Z, mu)
    y = w * breach(Z, capex, inp, model, x)
    p, se = float(y.mean()), float(y.std(ddof=1) / np.sqrt(n))
    return {"p": p, "se": se, "lo": p - z * se, "hi": p + z * se, "mean_weight": float(w.mean()),
            "mean_weight_se": float(w.std(ddof=1) / np.sqrt(n)), "share_breach_under_shift": float((y > 0).mean()),
            "effective_sample_size": float(w.sum()**2 / (w**2).sum())}


def crude(capex, inp, model, x, n, rng, z):
    Z = rng.standard_normal((n, len(inp["years"]), len(credit_mc.COMMODITIES)))
    f = breach(Z, capex, inp, model, x).astype(float)
    p, se = float(f.mean()), float(f.std(ddof=1) / np.sqrt(n))
    return {"p": p, "se": se, "lo": p - z * se, "hi": p + z * se}


def compare(capex, inp, model, x, n_pilot, n, seed, z, rho=None, max_iter=None):
    """IS vs crude at equal n on independent streams. SE ratio is crude SE / IS SE."""
    mu = shift_from_pilot(capex, inp, model, x, n_pilot, np.random.default_rng([seed, 41]), rho, max_iter)
    i = estimate(capex, inp, model, x, mu, n, np.random.default_rng([seed, 42]), z)
    c = crude(capex, inp, model, x, n, np.random.default_rng([seed, 43]), z)
    gap = abs(i["p"] - c["p"])
    ratio = c["se"] / i["se"] if i["se"] > 0 else None
    return {"capex": float(capex), "x": x, "n": n, "n_pilot": n_pilot, "is": i, "crude": c,
            "se_ratio_crude_over_is": ratio, "variance_reduction_factor": ratio**2 if ratio is not None else None,
            "abs_gap": gap, "combined_half_width": z * float(np.hypot(i["se"], c["se"])),
            "mu_norm": float(np.sqrt((mu**2).sum())), "mu_by_factor": mu.sum(axis=0).tolist()}


def diagnose(row, min_ess, k, z):
    """Adds reliability flags in place (decisions 68). The IS estimate is reliable only if the effective sample size is at
    least min_ess and the mean likelihood-ratio weight, whose expectation is 1, is within z standard errors of 1. Crude
    estimates with no hits get the rule-of-three bound k/n (crude paths are iid)."""
    i = row["is"]
    i["weight_check_ok"] = bool(abs(i["mean_weight"] - 1) <= z * i["mean_weight_se"])
    i["ess_ok"] = bool(i["effective_sample_size"] >= min_ess)
    row["is_reliable"] = i["weight_check_ok"] and i["ess_ok"]
    c = row["crude"]
    if c["p"] == 0:
        c["hi"], c["zero_hit_bound"] = k / row["n"], True
    if not row["is_reliable"]:
        row["variance_reduction_factor_note"] = "IS failed its diagnostics; the VRF is not meaningful"
    return row
