import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def hist_leverage(L_by_mode, thresholds, current, path, clip_max):
    fig, axes = plt.subplots(1, len(L_by_mode), figsize=(11, 4), sharey=True)
    for ax, (mode, L) in zip(np.atleast_1d(axes), L_by_mode.items()):
        ax.hist(np.clip(L, 0, clip_max), bins=60, color="#4C78A8")
        for t in thresholds:
            ax.axvline(t, color="#E45756", ls="--", label=f"{t}x threshold")
        ax.axvline(current[mode], color="black", label=f"current {current[mode]:.2f}x")
        ax.set_title(f"Month-12 ND/EBITDA ({mode})")
        ax.set_xlabel(f"ND / LTM EBITDA (clipped at {clip_max:g}x)")
        ax.legend(fontsize=8)
    np.atleast_1d(axes)[0].set_ylabel("paths")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


INK, INK_2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a"]
REF_LOW, REF_HIGH = "#8a8985", "#0b0b0b"


def _style(ax):
    ax.set_facecolor(SURFACE)
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(INK_2)
    ax.tick_params(colors=INK_2, labelsize=9)


def credit_breakeven(capex, curves, thresholds, target, guidance, points, path):
    """L_2030 vs constant annual capex (SAR bn). curves: {label: L array}. points: [(series index, capex, L)].
    target: (low, high) of the company leverage target range, for the labels."""
    fig, ax = plt.subplots(figsize=(9.5, 5.5), facecolor=SURFACE)
    _style(ax)
    x = np.asarray(capex) / 1e3
    for i, (label, y) in enumerate(curves.items()):
        ax.plot(x, y, color=SERIES[i], lw=2, label=label, zorder=3)
        ax.annotate(label, (x[-1], y[-1]), xytext=(5, 0), textcoords="offset points", va="center", fontsize=9, color=INK)
    low, high = thresholds
    ax.axhline(low, color=REF_LOW, ls="--", lw=1.2, zorder=2)
    ax.axhline(high, color=REF_HIGH, ls="--", lw=1.2, zorder=2)
    right = x[-1] + 2.5
    rng = f"{target[0]:g}-{target[1]:g}x"
    ax.text(right, high, f"{high:.1f}x: Ma'aden policy ceiling (top of {rng} target)", va="bottom", ha="right", fontsize=9,
            color=INK)
    ax.annotate(f"{low:.1f}x: inside the {rng} target", (right, low), xytext=(0, -3), textcoords="offset points", va="top",
                ha="right", fontsize=9, color=INK_2)
    ax.axvline(guidance / 1e3, color=INK_2, ls=":", lw=1.4, zorder=2)
    top = max(y.max() for y in curves.values())
    ax.text(guidance / 1e3, top, f" 2026 guidance {guidance / 1e3:.1f}bn (marker, not a forecast)", va="top", ha="left",
            fontsize=9, color=INK_2)
    for i, c, l in points:
        above = l == high
        ax.plot(c / 1e3, l, "o", ms=8, color=SERIES[i], mec=SURFACE, mew=2, zorder=4)
        ax.annotate(f"{c / 1e3:.1f}", (c / 1e3, l), xytext=(-6, 7) if above else (7, -12), textcoords="offset points",
                    ha="right" if above else "left", fontsize=8.5, color=INK)
    ax.set_xlim(x[0], x[-1] + 2.6)
    ax.set_xlabel("Constant annual capex, 2026-2030 (SAR bn)", color=INK_2)
    ax.set_ylabel("Net debt / EBITDA at end-2030 (x)", color=INK_2)
    ax.set_title("End-2030 leverage against capex; markers show breakeven capex (SAR bn)", loc="left", color=INK, fontsize=11)
    ax.legend(loc="upper left", frameon=False, fontsize=9, title="FY25 EBITDA x multiplier, flat", title_fontsize=9,
              bbox_to_anchor=(0.0, 1.0))
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def credit_mc_breach(table, thresholds, guidance, n_paths, path):
    """P(breach) vs capex with CI bands. thresholds: {key: x}. table: rows from credit_mc.capex_table."""
    fig, ax = plt.subplots(figsize=(9.5, 5.5), facecolor=SURFACE)
    _style(ax)
    x = np.array([r["capex"] for r in table]) / 1e3
    for i, (k, thr) in enumerate(thresholds.items()):
        anyyr = [r[k]["any_year"] for r in table]
        end = [r[k]["end_2030"] for r in table]
        ax.fill_between(x, [a["lo"] for a in anyyr], [a["hi"] for a in anyyr], color=SERIES[i], alpha=0.2, lw=0, zorder=2)
        ax.plot(x, [a["p"] for a in anyyr], color=SERIES[i], lw=2, label=f"P(max L > {thr:.1f}x), any year 2026-2030", zorder=3)
        ax.plot(x, [a["p"] for a in end], color=SERIES[i], lw=1.5, ls="--", label=f"P(L_2030 > {thr:.1f}x)", zorder=3)
    ax.axvline(guidance / 1e3, color=INK_2, ls=":", lw=1.4, zorder=2)
    ax.text(guidance / 1e3, 0.02, f" 2026 guidance {guidance / 1e3:.1f}bn (marker, not a forecast)", ha="left", va="bottom",
            fontsize=9, color=INK_2)
    ax.set_ylim(0, 1)
    ax.set_xlim(x[0], x[-1])
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_xlabel("Constant annual capex, 2026-2030 (SAR bn)", color=INK_2)
    ax.set_ylabel("Probability", color=INK_2)
    ax.set_title(f"Breach probability against capex ({n_paths:,} paths; bands: 95% CI on antithetic pair means)", loc="left",
                 color=INK, fontsize=11)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def credit_mc_curve(rows, label, thresholds, path):
    """P(max L > x) against x at one capex level."""
    fig, ax = plt.subplots(figsize=(8, 4.5), facecolor=SURFACE)
    _style(ax)
    x = [r["x"] for r in rows]
    ax.fill_between(x, [r["lo"] for r in rows], [r["hi"] for r in rows], color=SERIES[0], alpha=0.2, lw=0)
    ax.plot(x, [r["p"] for r in rows], color=SERIES[0], lw=2)
    for t in thresholds:
        ax.axvline(t, color=INK_2, ls="--", lw=1)
    ax.set_ylim(0, 1)
    ax.set_xlim(x[0], x[-1])
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_xlabel("Leverage level x (net debt / EBITDA)", color=INK_2)
    ax.set_ylabel("P(max L > x), 2026-2030", color=INK_2)
    ax.set_title(f"Breach curve: {label}", loc="left", color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def replication_curve(rows, target, path):
    """SE against n on log axes, with the 1/sqrt(n) line through the first point."""
    fig, ax = plt.subplots(figsize=(8, 4.5), facecolor=SURFACE)
    _style(ax)
    n = np.array([r["n"] for r in rows], dtype=float)
    se = np.array([r["se"] for r in rows])
    ax.plot(n, se[0] * np.sqrt(n[0] / n), color=INK_2, ls="--", lw=1.2, label="1/sqrt(n) from the first point")
    ax.plot(n, se, "o-", color=SERIES[0], lw=2, ms=8, mec=SURFACE, mew=2, label="Antithetic pair-mean SE")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(n, [f"{int(v):,}" for v in n])
    ax.minorticks_off()
    ax.set_yticks(se, [f"{v:.4f}" for v in se])
    ax.set_xlabel("Paths (n)", color=INK_2)
    ax.set_ylabel("Standard error", color=INK_2)
    ax.set_title(f"Replication curve: {target}", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def qq_returns(returns, ks, path):
    """Normal Q-Q of standardized monthly log returns, one panel per commodity."""
    from scipy import stats
    fig, axes = plt.subplots(1, len(returns), figsize=(11, 4), facecolor=SURFACE, sharex=True, sharey=True)
    for ax, (name, r) in zip(np.atleast_1d(axes), returns.items()):
        _style(ax)
        z = np.sort((r - r.mean()) / r.std(ddof=1))
        q = stats.norm.ppf((np.arange(1, len(z) + 1) - 0.5) / len(z))
        ax.plot(q, q, color=INK_2, ls="--", lw=1.2)
        ax.plot(q, z, "o", ms=3.5, color=SERIES[0])
        ax.set_title(f"{name}: Lilliefors p = {ks[name]:.3f}", loc="left", color=INK, fontsize=10)
        ax.set_xlabel("Normal quantile", color=INK_2)
    np.atleast_1d(axes)[0].set_ylabel("Standardized monthly log return", color=INK_2)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def passthrough_breach(pt, guidance, path):
    """Left: P(max L > high) vs capex at the reported pass-through values, 95% CI bands, limit lines, frontier marks.
    Right: zero-capex P(max L > high) across the full pass-through grid with CIs."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), facecolor=SURFACE, gridspec_kw={"width_ratios": [1.6, 1]})
    ax = axes[0]
    _style(ax)
    x_hi = pt["threshold_high"]
    for i, (b, blk) in enumerate(pt["by_beta"].items()):
        rows = blk["capex_grid"]["high"]
        x = np.array([r["capex"] for r in rows]) / 1e3
        ax.fill_between(x, [r["lo"] for r in rows], [r["hi"] for r in rows], color=SERIES[i], alpha=0.2, lw=0)
        ax.plot(x, [r["p"] for r in rows], color=SERIES[i], lw=2, label=f"pass-through {float(b):.2f}")
        s = blk["frontier"]["high"][str(min(pt["limits"]))]["s_star_ucb"]
        if s is not None:
            ax.plot(s / 1e3, min(pt["limits"]), "o", ms=8, color=SERIES[i], mec=SURFACE, mew=2, zorder=4)
    for lim in pt["limits"]:
        ax.axhline(lim, color=INK_2, ls="--", lw=1)
        ax.text(0.2, lim, f"{lim:.0%} limit", va="bottom", fontsize=8.5, color=INK_2)
    ax.axvline(guidance / 1e3, color=INK_2, ls=":", lw=1.2)
    ax.text(guidance / 1e3, 0.95, f" 2026 guidance {guidance / 1e3:.1f}bn (marker)", va="top", fontsize=8.5, color=INK_2)
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_xlabel("Constant annual capex, 2026-2030 (SAR bn)", color=INK_2)
    ax.set_ylabel(f"P(max L > {x_hi:.1f}x), 2026-2030", color=INK_2)
    ax.set_title(f"Breach vs capex by pass-through ({pt['n_paths']:,} paths, 95% CI); dots = s* at {min(pt['limits']):.0%}", loc="left", color=INK, fontsize=10.5)
    ax.legend(loc="center right", frameon=False, fontsize=9)
    ax = axes[1]
    _style(ax)
    b = [r["beta"] for r in pt["surface_high"]]
    z0 = [r["rows"][0] for r in pt["surface_high"]]
    p = np.array([r["p"] for r in z0])
    ax.errorbar(b, p, yerr=[p - np.array([r["lo"] for r in z0]), np.array([r["hi"] for r in z0]) - p], fmt="o-", color=SERIES[0],
                lw=2, ms=6, capsize=3)
    for lim in pt["limits"]:
        ax.axhline(lim, color=INK_2, ls="--", lw=1)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_xlabel("Pass-through (1.0 = costs fixed)", color=INK_2)
    ax.set_ylabel(f"P(max L > {x_hi:.1f}x) at zero capex", color=INK_2)
    ax.set_title("Zero-capex breach is a cost assumption", loc="left", color=INK, fontsize=10.5)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def passthrough_regression(reg, grid, path):
    """Per-segment OLS pass-through slope with 95% t-interval, both specifications, against the modeled axis."""
    fig, ax = plt.subplots(figsize=(9.5, 4.6), facecolor=SURFACE)
    _style(ax)
    names = {"aluminum": "Aluminium", "dap": "Phosphate (DAP)", "gold": "Gold"}
    specs = (("price_x_volume", "price x volume x FX"), ("price_only", "price only"))
    segs = list(reg["segments"])
    for j, (spec, label) in enumerate(specs):
        for i, s in enumerate(segs):
            r = reg["segments"][s][spec]
            y = i + (0.15 if j == 0 else -0.15)
            ax.errorbar(r["slope"], y, xerr=[[r["slope"] - r["lo"]], [r["hi"] - r["slope"]]], fmt="o", color=SERIES[j], capsize=4,
                        lw=2, label=label if i == 0 else None)
            ax.annotate(f"n={r['n']}", (r["hi"], y), xytext=(5, 0), textcoords="offset points", va="center", fontsize=8, color=INK_2)
    ax.axvspan(min(grid), max(grid), color=GRID, alpha=0.8, zorder=0, label="modeled axis")
    ax.axvline(1, color=INK, ls="--", lw=1)
    ax.text(1, len(segs) - 0.45, " 1.0 = costs fixed", fontsize=8.5, color=INK, va="bottom")
    ax.set_yticks(range(len(segs)))
    ax.set_yticklabels([names.get(s, s) for s in segs])
    ax.set_ylim(-0.6, len(segs) - 0.2)
    ax.set_xlabel("Estimated pass-through (EBITDA change / revenue change at constant cost)", color=INK_2)
    ax.set_title(f"Quarterly regressions cannot pin pass-through (95% t-intervals, {reg['quarters_tried'][0]} to {reg['quarters_tried'][-1]})",
                 loc="left", color=INK, fontsize=10.5)
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def frontier_by_passthrough(rows, limits, guidance, path):
    """Grouped bars: Q12 capex frontier (UCB rule) by pass-through, for each policy and limit. rows: [{beta, policy, limit, s}]
    with s None when infeasible (drawn as an empty marker at zero)."""
    betas = sorted({r["beta"] for r in rows})
    groups = [(p, lim) for p in dict.fromkeys(r["policy"] for r in rows) for lim in limits]
    fig, ax = plt.subplots(figsize=(9.5, 4.8), facecolor=SURFACE)
    _style(ax)
    w = 0.8 / len(groups)
    for j, (pol, lim) in enumerate(groups):
        for i, b in enumerate(betas):
            r = next(r for r in rows if r["beta"] == b and r["policy"] == pol and r["limit"] == lim)
            x = i + (j - (len(groups) - 1) / 2) * w
            color = SERIES[j // len(limits) % len(SERIES)]
            if r["s"] is None:
                ax.plot(x, 0.15, "x", color=color, ms=8)
            else:
                ax.bar(x, r["s"] / 1e3, w * 0.92, color=color, alpha=1.0 if lim == limits[0] else 0.5,
                       label=f"{pol}, {lim:.0%} limit" if i == 0 else None)
    ax.axhline(guidance / 1e3, color=INK_2, ls=":", lw=1.2)
    ax.text(len(betas) - 0.5, guidance / 1e3, f"2026 guidance {guidance / 1e3:.1f}bn (marker)", ha="right", va="bottom", fontsize=8.5, color=INK_2)
    ax.set_xticks(range(len(betas)))
    ax.set_xticklabels([f"pass-through {b:.2f}" for b in betas])
    ax.set_ylabel("Largest constant capex meeting the limit (SAR bn)", color=INK_2)
    ax.set_title("Capex frontier by pass-through (95% UCB rule; x = infeasible)", loc="left", color=INK, fontsize=10.5)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right", bbox_to_anchor=(1.0, 0.92))
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)
