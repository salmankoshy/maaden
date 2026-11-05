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


def tail_figure(rows, xs, guidance, path):
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), facecolor=SURFACE)
    ax = axes[0]
    _style(ax)
    by = {r["capex"]: r for r in rows}
    picks = [0.0, 10000.0, guidance, max(by)]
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
