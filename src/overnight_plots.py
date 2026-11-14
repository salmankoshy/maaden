"""Figures for the overnight items."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from src.plots import INK, INK_2, SERIES, SURFACE, _style

SERIES4 = SERIES + ["#eda100"]


def _pct(ax):
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")


def _finish(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def _capex_axis(ax, guidance=None):
    ax.set_xlabel("Constant annual capex (SAR bn)", color=INK_2)
    if guidance is not None:
        ax.axvline(guidance / 1e3, color=INK_2, ls=":", lw=1.2)


def tail_figure(rows, xs, guidance, path, picks):
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), facecolor=SURFACE)
    ax = axes[0]
    _style(ax)
    by = {r["capex"]: r for r in rows}
    picks = [c for c in picks if c in by]
    for i, c in enumerate(picks):
        ax.plot(xs, by[c]["breach_curve"], color=SERIES4[i], lw=2, label=f"Capex {c / 1e3:.1f}bn")
    ax.set_ylim(0, 1)
    _pct(ax)
    ax.set_xlabel("Leverage level x", color=INK_2)
    ax.set_ylabel("P(max L > x), 2026-2030", color=INK_2)
    ax.set_title("Breach curve at four capex levels", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    ax = axes[1]
    _style(ax)
    c = np.array([r["capex"] for r in rows]) / 1e3
    ax.plot(c, [r["reverse_stress_flat"] for r in rows], color=SERIES4[0], lw=2, label="Flat FY25 EBITDA")
    ax.plot(c, [r["reverse_stress_path_median"] for r in rows], color=SERIES4[1], lw=2, label="Median path")
    ax.plot(c, [r["reverse_stress_path_p5"] for r in rows], color=SERIES4[2], lw=2, label="5th percentile path")
    ax.set_ylim(0, 1)
    _pct(ax)
    _capex_axis(ax, guidance)
    ax.set_ylabel("Uniform EBITDA haircut to reach 3.0x", color=INK_2)
    ax.set_title("Reverse stress test", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    _finish(fig, path)


def diff_band(ax, x, rows, color, label, prefix="diff_"):
    ax.fill_between(x, [r[prefix + "lo"] for r in rows], [r[prefix + "hi"] for r in rows], color=color, alpha=0.2, lw=0)
    ax.plot(x, [r[prefix + "diff"] for r in rows], color=color, lw=2, label=label)
    ax.axhline(0, color=INK_2, lw=1)


def corporate_figure(rows, x, guidance, path):
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), facecolor=SURFACE)
    c = np.array([r["capex"] for r in rows]) / 1e3
    ax = axes[0]
    _style(ax)
    ax.plot(c, [r["p_fixed"] for r in rows], color=SERIES4[0], lw=2, label="Fixed gap")
    ax.plot(c, [r["p_resampled"] for r in rows], color=SERIES4[1], lw=2, ls="--", label="Resampled gap")
    ax.set_ylim(0, 1)
    _pct(ax)
    _capex_axis(ax, guidance)
    ax.set_ylabel(f"P(max L > {x:.1f}x)", color=INK_2)
    ax.set_title("Breach probability, two corporate cost models", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    ax = axes[1]
    _style(ax)
    diff_band(ax, c, rows, SERIES4[0], "Resampled minus fixed")
    ax.yaxis.set_major_formatter(lambda v, _: f"{100 * v:.1f} pts")
    _capex_axis(ax, guidance)
    ax.set_title("Paired difference with 95% CI", loc="left", color=INK, fontsize=11)
    _finish(fig, path)


def importance_figure(rows, x, path):
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), facecolor=SURFACE)
    c = np.array([r["capex"] for r in rows]) / 1e3
    ax = axes[0]
    _style(ax)
    for key, label, color in (("crude", "Crude", SERIES4[1]), ("is", "Importance sampling", SERIES4[0])):
        ax.errorbar(c, [r[key]["p"] for r in rows], yerr=[r[key]["p"] - r[key]["lo"] for r in rows], color=color, lw=2,
                    capsize=3, label=label)
    _pct(ax)
    _capex_axis(ax)
    ax.set_ylabel(f"P(max L > {x:.1f}x)", color=INK_2)
    ax.set_title("Estimates at equal n, with 95% CI", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    ax = axes[1]
    _style(ax)
    ax.plot(c, [np.nan if r["se_ratio_crude_over_is"] is None else r["se_ratio_crude_over_is"] for r in rows], "o-", color=SERIES4[0], lw=2, ms=8, mec=SURFACE, mew=2)
    ax.axhline(1, color=INK_2, lw=1)
    ax.set_ylim(bottom=0)
    _capex_axis(ax)
    ax.set_ylabel("Crude SE / IS SE", color=INK_2)
    ax.set_title("SE ratio at equal n", loc="left", color=INK, fontsize=11)
    _finish(fig, path)


def ou_figure(rows, xs, curve, guidance, x, path):
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), facecolor=SURFACE)
    c = np.array([r["capex"] for r in rows]) / 1e3
    ax = axes[0]
    _style(ax)
    for key, label, col in (("p_gbm", "GBM (Tier 2)", SERIES4[0]), ("p_ou_hat", "OU, raw phi", SERIES4[1]), ("p_ou_c", "OU, Kendall-corrected phi", SERIES4[2])):
        ax.fill_between(c, [r[key]["lo"] for r in rows], [r[key]["hi"] for r in rows], color=col, alpha=0.2, lw=0)
        ax.plot(c, [r[key]["p"] for r in rows], color=col, lw=2, label=label)
    ax.set_ylim(0, 1)
    _pct(ax)
    _capex_axis(ax, guidance)
    ax.set_ylabel(f"P(max L > {x:.1f}x)", color=INK_2)
    ax.set_title("Breach probability against capex, by price model", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    ax = axes[1]
    _style(ax)
    cur = curve[str(guidance)]
    ax.plot(xs, cur["gbm"], color=SERIES4[0], lw=2, label="GBM")
    ax.plot(xs, cur["ou_hat"], color=SERIES4[1], lw=2, label="OU, raw phi")
    ax.plot(xs, cur["ou_c"], color=SERIES4[2], lw=2, label="OU, Kendall-corrected phi")
    ax.set_ylim(0, 1)
    _pct(ax)
    ax.set_xlabel("Leverage level x", color=INK_2)
    ax.set_ylabel("P(max L > x)", color=INK_2)
    ax.set_title(f"Breach curve, capex {guidance / 1e3:.1f}bn (grid point, not a forecast)", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    _finish(fig, path)


def backtest_figures(overall, fans, target, path_cov, path_fan):
    fig, ax = plt.subplots(figsize=(9, 4.4), facecolor=SURFACE)
    _style(ax)
    names = list(overall)
    models = [("gbm", "GBM"), ("ou_raw", "OU, raw phi"), ("ou_kendall", "OU, Kendall phi")]
    w = 0.26
    for i, (m, label) in enumerate(models):
        xs = np.arange(len(names)) + (i - 1) * w
        vals = [overall[c]["full"][m] for c in names]
        ax.bar(xs, [v["coverage"] for v in vals], width=w - 0.03, color=SERIES4[i], label=label,
               yerr=[v["coverage"] - v["lo"] for v in vals], ecolor=INK_2, capsize=3)
    ax.axhline(target, color=INK, ls="--", lw=1.2)
    ax.text(len(names) - 0.5, target, f" {target:.0%} target", va="bottom", ha="right", fontsize=9, color=INK)
    ax.set_xticks(np.arange(len(names)), names)
    ax.set_ylim(0, 1)
    _pct(ax)
    ax.set_ylabel("Share of realized prices inside P5-P95", color=INK_2)
    ax.set_title("12-month-ahead coverage, rolling 10-year fits (95% CI, Newey-West)", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    _finish(fig, path_cov)
    fig, axes = plt.subplots(1, len(fans), figsize=(12, 4.2), facecolor=SURFACE)
    for ax, (c, f) in zip(axes, fans.items()):
        _style(ax)
        t = np.arange(len(f["actual"]))
        ax.fill_between(t, f["gbm_lo"], f["gbm_hi"], color=SERIES4[0], alpha=0.2, lw=0, label="GBM P5-P95")
        ax.plot(t, f["ou_lo"], color=SERIES4[1], lw=1.5, ls="--", label="OU P5-P95")
        ax.plot(t, f["ou_hi"], color=SERIES4[1], lw=1.5, ls="--")
        ax.plot(t, f["actual"], color=INK, lw=2, label="Actual")
        ax.set_xticks(t[::12], f["dates"][::12])
        ax.set_title(f"{c}: fit on pre-2020 only", loc="left", color=INK, fontsize=10)
        ax.set_ylabel("USD per unit", color=INK_2)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left")
    _finish(fig, path_fan)


def collar_figure(out, guidance, label, tag, path):
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), facecolor=SURFACE)
    rows = out["gbm"]["rows"]
    ratios = [h for h in out["ratios"] if h > 0]
    ax = axes[0]
    _style(ax)
    for i, h in enumerate(ratios):
        sub = [r for r in rows if r["ratio"] == h]
        c = np.array([r["capex"] for r in sub]) / 1e3
        ax.fill_between(c, [r["lo"] for r in sub], [r["hi"] for r in sub], color=SERIES4[i], alpha=0.2, lw=0)
        ax.plot(c, [r["diff"] for r in sub], color=SERIES4[i], lw=2, label=f"Hedge {h:.0%} of production")
    ax.axhline(0, color=INK_2, lw=1)
    ax.yaxis.set_major_formatter(lambda v, _: f"{100 * v:.1f} pts")
    _capex_axis(ax, guidance)
    ax.set_ylabel(f"Change in P(max L > {out['threshold']:.1f}x) vs no hedge", color=INK_2)
    ax.set_title(f"{label}: breach change, GBM paths, 95% CI", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    ax = axes[1]
    _style(ax)
    pnl = [p for p in out["gbm"]["pnl"] if p["ratio"] > 0]
    x = np.arange(len(pnl))
    w = 0.26
    for j, (k, lab) in enumerate((("floor_gain_per_year", "Floor gain"), ("upside_given_up_per_year", "Upside given up"), ("pnl_per_year", "Net P&L"))):
        ax.bar(x + (j - 1) * w, [p[k]["diff"] for p in pnl], width=w - 0.03, color=SERIES4[j], label=lab,
               yerr=[p[k]["hi"] - p[k]["diff"] for p in pnl], ecolor=INK_2, capsize=3)
    ax.axhline(0, color=INK_2, lw=1)
    ax.set_xticks(x, [f"{p['ratio']:.0%}" for p in pnl])
    ax.set_xlabel("Hedge ratio", color=INK_2)
    ax.set_ylabel("SAR m per year, expected under P", color=INK_2)
    ax.set_title("Expected collar legs (zero-drift P)", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    _finish(fig, path)


def deferral_figure(rows, guidance, x, path):
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), facecolor=SURFACE)
    ax = axes[0]
    _style(ax)
    tr = sorted({r["trigger"] for r in rows})[1]
    roic = sorted({r["roic"] for r in rows})[2]
    for i, f in enumerate(sorted({r["defer"] for r in rows})):
        sub = [r for r in rows if r["trigger"] == tr and r["roic"] == roic and r["defer"] == f]
        c = np.array([r["capex"] for r in sub]) / 1e3
        ax.fill_between(c, [r["lo"] for r in sub], [r["hi"] for r in sub], color=SERIES4[i], alpha=0.2, lw=0)
        ax.plot(c, [r["diff"] for r in sub], color=SERIES4[i], lw=2, label=f"Defer {f:.0%}")
    ax.axhline(0, color=INK_2, lw=1)
    ax.yaxis.set_major_formatter(lambda v, _: f"{100 * v:.0f} pts")
    _capex_axis(ax, guidance)
    ax.set_ylabel(f"Change in P(max L > {x:.1f}x) vs no policy", color=INK_2)
    ax.set_title(f"Trigger {tr:.2f}x, ROIC {roic:.0%}, 95% CI", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    ax = axes[1]
    _style(ax)
    caps = sorted({r["capex"] for r in rows})
    near = min(caps, key=lambda c: abs(c - guidance))
    for i, ro in enumerate(sorted({r["roic"] for r in rows})):
        sub = [r for r in rows if r["capex"] == near and r["roic"] == ro]
        ax.scatter([r["ebitda_forgone_per_year"]["mean"] for r in sub], [100 * r["diff"] for r in sub], s=42, color=SERIES4[i], edgecolor=SURFACE, label=f"ROIC {ro:.0%}")
    ax.set_xlabel("Expected EBITDA forgone, SAR m per year", color=INK_2)
    ax.set_ylabel("Change in breach probability, pts", color=INK_2)
    ax.set_title(f"Trade-off across rules, capex {near / 1e3:.0f}bn (grid point, not a forecast)", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    _finish(fig, path)


def disruption_figure(rows, guidance, x, path):
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), facecolor=SURFACE)
    ax = axes[0]
    _style(ax)
    for i, lam in enumerate(sorted({r["lambda"] for r in rows if r["lambda"] > 0})):
        sub = [r for r in rows if r["lambda"] == lam and r["mean_months"] == 3 and r["haircut"] == 0.5 and r["law"] == "exponential"]
        c = np.array([r["capex"] for r in sub]) / 1e3
        ax.fill_between(c, [r["lo"] for r in sub], [r["hi"] for r in sub], color=SERIES4[i], alpha=0.2, lw=0)
        ax.plot(c, [r["diff"] for r in sub], color=SERIES4[i], lw=2, label=f"{lam:g} outages a year")
    ax.axhline(0, color=INK_2, lw=1)
    ax.yaxis.set_major_formatter(lambda v, _: f"{100 * v:.0f} pts")
    _capex_axis(ax, guidance)
    ax.set_ylabel(f"Change in P(max L > {x:.1f}x) vs no outages", color=INK_2)
    ax.set_title("Mean 3 months, haircut 50%, exponential, 95% CI", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    ax = axes[1]
    _style(ax)
    for i, law in enumerate(("exponential", "triangular")):
        sub = [r for r in rows if r["lambda"] == 0.5 and r["mean_months"] == 6 and r["haircut"] == 0.5 and r["law"] == law]
        c = np.array([r["capex"] for r in sub]) / 1e3
        ax.fill_between(c, [r["lo"] for r in sub], [r["hi"] for r in sub], color=SERIES4[i], alpha=0.2, lw=0)
        ax.plot(c, [r["diff"] for r in sub], color=SERIES4[i], lw=2, label=law.capitalize())
    ax.axhline(0, color=INK_2, lw=1)
    ax.yaxis.set_major_formatter(lambda v, _: f"{100 * v:.0f} pts")
    _capex_axis(ax, guidance)
    ax.set_ylabel("Change vs no outages", color=INK_2)
    ax.set_title("Duration law, 0.5 a year, mean 6 months, haircut 50%", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    _finish(fig, path)


def rates_figure(rows, guidance, x, path):
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), facecolor=SURFACE)
    shares = sorted({r["swap_share"] for r in rows})
    ax = axes[0]
    _style(ax)
    for i, h in enumerate(shares):
        sub = [r for r in rows if r["swap_share"] == h]
        c = np.array([r["capex"] for r in sub]) / 1e3
        ax.fill_between(c, [r["vs_constant"]["lo"] for r in sub], [r["vs_constant"]["hi"] for r in sub], color=SERIES4[i], alpha=0.2, lw=0)
        ax.plot(c, [r["vs_constant"]["diff"] for r in sub], color=SERIES4[i], lw=2, label=f"Swap {h:.0%} of floating")
    ax.axhline(0, color=INK_2, lw=1)
    ax.yaxis.set_major_formatter(lambda v, _: f"{100 * v:.1f} pts")
    _capex_axis(ax, guidance)
    ax.set_ylabel(f"Change in P(max L > {x:.1f}x) vs constant rate", color=INK_2)
    ax.set_title("Vasicek floating rate vs the Tier 2 constant rate, 95% CI", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    ax = axes[1]
    _style(ax)
    for i, h in enumerate(s for s in shares if s > 0):
        sub = [r for r in rows if r["swap_share"] == h]
        c = np.array([r["capex"] for r in sub]) / 1e3
        ax.fill_between(c, [r["extra_interest_per_year"]["lo"] for r in sub], [r["extra_interest_per_year"]["hi"] for r in sub], color=SERIES4[i + 1], alpha=0.2, lw=0)
        ax.plot(c, [r["extra_interest_per_year"]["mean"] for r in sub], color=SERIES4[i + 1], lw=2, label=f"Swap {h:.0%} of floating")
    ax.axhline(0, color=INK_2, lw=1)
    _capex_axis(ax, guidance)
    ax.set_ylabel("Extra interest vs unswapped, SAR m per year", color=INK_2)
    ax.set_title("Expected cost of the swap under P, 95% CI", loc="left", color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    _finish(fig, path)


def frontier_figure(front, limits, guidance, path):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.6), facecolor=SURFACE)
    unswapped = [r for r in front if r["swap"] == 0]
    y = np.arange(len(unswapped))
    for ax, name, title in ((axes[0], "gbm", "GBM prices"), (axes[1], "ou", "OU prices, raw phi")):
        _style(ax)
        for i, lim in enumerate(sorted(limits, reverse=True)):
            vals = [(r[f"{name}_{lim}"] or 0) / 1e3 for r in unswapped]
            ax.barh(y, vals, height=0.62, color=SERIES4[3 - i], label=f"P(breach) <= {lim:.0%}")
        ax.axvline(guidance / 1e3, color=INK, ls="--", lw=1.2)
        ax.set_yticks(y, [r["config"].replace(", swap 0%", "") for r in unswapped] if ax is axes[0] else [""] * len(y), fontsize=8)
        ax.invert_yaxis()
        ax.set_xlabel("Largest flat capex meeting the limit, SAR bn a year", color=INK_2)
        ax.set_title(title, loc="left", color=INK, fontsize=11)
    axes[0].legend(frameon=False, fontsize=8, loc="lower right")
    _finish(fig, path)


def vr_figure(rows, path):
    fig, ax = plt.subplots(figsize=(10, 0.32 * len(rows) + 1.4), facecolor=SURFACE)
    _style(ax)
    techs = ["antithetic", "CRN", "control variate", "importance sampling"]
    y = np.arange(len(rows))
    ax.barh(y, [r["variance_reduction_factor"] for r in rows], height=0.66, color=[SERIES4[techs.index(r["technique"])] for r in rows])
    ax.set_xscale("log")
    ax.axvline(1, color=INK_2, lw=1)
    ax.set_yticks(y, [f"{r['technique']}: {r['estimand']}" for r in rows], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("Variance reduction factor (SE without / SE with)^2, log scale", color=INK_2)
    ax.set_title("Variance reduction at equal n", loc="left", color=INK, fontsize=11)
    _finish(fig, path)
