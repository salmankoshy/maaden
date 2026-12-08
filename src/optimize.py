"""Policy search on common draws: ranking and selection (subset, KN) and the capex frontier by sample average approximation."""
import numpy as np
from scipy import stats

from src import collar, credit_mc, policy_sim, rates


def eta(alpha, k, n0):
    """KN constant: eta = 1/2 [(2 alpha / (k - 1))^(-2 / (n0 - 1)) - 1]."""
    return 0.5 * ((2 * alpha / (k - 1)) ** (-2 / (n0 - 1)) - 1)


def kn(Y, alpha, delta, n0):
    """Kim-Nelson fully sequential selection, smaller mean is better. Y: (reps, k). Variances of differences come from the
    first n0 reps. Stops at one survivor or when reps run out, which leaves ties. Returns survivors, best and reps used."""
    N, k = Y.shape
    if k == 1:
        return {"survivors": [0], "best": 0, "reps_used": 0, "h2": None}
    h2 = 2 * eta(alpha, k, n0) * (n0 - 1)
    first = Y[:n0]
    S2 = np.empty((k, k))
    for i in range(k):
        S2[i] = (first[:, [i]] - first).var(axis=0, ddof=1)
    alive = np.arange(k)
    cum = Y[:n0].sum(axis=0)
    r = n0
    while True:
        m = cum[alive] / r
        W = np.maximum(0.0, delta / (2 * r) * (h2 * S2[np.ix_(alive, alive)] / delta**2 - r))
        keep = (m[:, None] <= m[None, :] + W).all(axis=1)
        alive = alive[keep]
        if len(alive) == 1 or r == N:
            break
        cum += Y[r]
        r += 1
    means = cum[alive] / r
    return {"survivors": alive.tolist(), "best": int(alive[np.argmin(means)]), "reps_used": r, "h2": float(h2)}


def subset(Y, alpha, n0, step, max_reps):
    """Subset selection, smaller mean is better: keep i if its mean is within t S_ij / sqrt(r) of every other, adding step
    reps until one is left or max_reps. The look at each stage is not adjusted, so alpha is nominal."""
    k = Y.shape[1]
    alive = np.arange(k)
    r = n0
    history = []
    t_level = (1 - alpha) ** (1 / (k - 1)) if k > 1 else 1.0
    while k > 1:
        y = Y[:r][:, alive]
        m = y.mean(axis=0)
        t = stats.t.ppf(t_level, r - 1)
        S2 = np.array([(y[:, [i]] - y).var(axis=0, ddof=1) for i in range(len(alive))])
        keep = (m[:, None] <= m[None, :] + t * np.sqrt(S2 / r)).all(axis=1)
        alive = alive[keep]
        history.append({"reps": r, "size": len(alive)})
        if len(alive) == 1 or r + step > min(max_reps, len(Y)):
            break
        r += step
    return {"survivors": alive.tolist(), "reps_used": r, "history": history}


def frontier(p_of_capex, low, high, limit, tol):
    """Largest capex with p_of_capex <= limit by bisection, for a function increasing in capex on fixed draws. None if low
    already fails. Called with the UCB of p, this is the plan section 4 rule s* = max s with UCB95[p_hat(s)] <= p_max."""
    if p_of_capex(low) > limit:
        return None
    if p_of_capex(high) <= limit:
        return float(high)
    a, b = low, high
    while b - a > tol:
        mid = 0.5 * (a + b)
        if p_of_capex(mid) <= limit:
            a = mid
        else:
            b = mid
    return float(a)


def configs(hedges, rules, swaps):
    """Hedge ratio x deferral rule x swap share. rules: (trigger, defer), or (None, 0.0) for no deferral."""
    return [{"hedge": float(h), "trigger": tr, "defer": float(f), "swap": float(s)} for h in hedges for tr, f in rules for s in swaps]


def world(E, P, s_annual, model, floor_ratio, call_ratio, inp, floating, s0, K, swaps):
    """Common draws for all configs: EBITDA, collar P&L at ratio 1, and all-in rate paths by swap share."""
    return {"E": E, "cash": collar.hedge_cash(P, model, floor_ratio, call_ratio, 1.0),
            "rate": {float(s): rates.effective_rate(s_annual, inp["r"], floating, s0, float(s), K) for s in swaps}}


def run(w, cfg, capex, inp, roic, lag):
    return policy_sim.simulate(w["E"] + cfg["hedge"] * w["cash"], capex, inp, rate=w["rate"][cfg["swap"]], trigger=cfg["trigger"], defer=cfg["defer"], roic=roic, lag=lag)


def breach_p(w, cfg, capex, inp, roic, lag, x):
    return float(policy_sim.breach(run(w, cfg, capex, inp, roic, lag), x).mean())


def breach_ucb(w, cfg, capex, inp, roic, lag, x, z):
    """Upper end of the antithetic pair-mean CI for P(max L > x). The frontier rule uses this, not the point estimate."""
    return credit_mc.pair_ci(policy_sim.breach(run(w, cfg, capex, inp, roic, lag), x), z)["hi"]


def breach_lcb(w, cfg, capex, inp, roic, lag, x, z):
    """Lower end of the same CI. The frontier at the LCB is the other end of s*'s sampling range (F8)."""
    return credit_mc.pair_ci(policy_sim.breach(run(w, cfg, capex, inp, roic, lag), x), z)["lo"]


def path_cost(w, cfg, capex, inp, roic, lag):
    """Per-path SAR m a year: expected-value cost of the hedge (negative P&L), EBITDA forgone, and extra interest caused by
    the swap, measured against the same config unswapped. Lower debt from deferring is not credited here."""
    sim = run(w, cfg, capex, inp, roic, lag)
    hedge = -cfg["hedge"] * w["cash"].mean(axis=1)
    forgone = sim["ebitda_forgone"].mean(axis=1)
    extra = (sim["interest"] - run(w, {**cfg, "swap": 0.0}, capex, inp, roic, lag)["interest"]).mean(axis=1)
    return hedge + forgone + extra, {"hedge": hedge, "forgone": forgone, "swap": extra}


def pair_means(v):
    half = len(v) // 2
    return 0.5 * (v[:half] + v[half:])


def label(cfg):
    rule = "no deferral" if cfg["trigger"] is None else f"defer {cfg['defer']:.0%} above {cfg['trigger']:g}x"
    return f"hedge {cfg['hedge']:.0%}, {rule}, swap {cfg['swap']:.0%}"


def ci(flags, z):
    return credit_mc.pair_ci(flags, z)


def distinct(flag_list):
    """Group configurations whose per-path outputs are identical (for example, deferral rules at a capex they never
    trigger at). Returns a list of index groups in first-appearance order; selection runs on one member per group."""
    groups, seen = [], {}
    for i, f in enumerate(flag_list):
        k = np.asarray(f).tobytes()
        if k in seen:
            groups[seen[k]].append(i)
        else:
            seen[k] = len(groups)
            groups.append([i])
    return groups


def batch_means(v, size):
    """Means of consecutive batches of `size` values (the tail that does not fill a batch is dropped). Batching makes
    Bernoulli pair means close to normal, which KN and subset selection assume."""
    v = np.asarray(v, dtype=float)
    m = len(v) // size
    return v[: m * size].reshape(m, size).mean(axis=1)
