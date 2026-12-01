"""Variance-reduction summary: SE with and without each technique at equal n."""
import numpy as np


def vrf(se_without, se_with):
    """Variance reduction factor: how many times more paths the plain estimator needs for the same SE."""
    return float((se_without / se_with) ** 2) if se_with > 0 else float("inf")


def independent_diff_se(se_a, se_b):
    """SE of a difference of two estimates from independent streams."""
    return float(np.hypot(se_a, se_b))


def row(technique, estimand, n, se_without, se_with, source, df_without=None, df_with=None, tail=None):
    """One table row. With degrees of freedom and a tail, adds an approximate F interval on the VRF (F8)."""
    out = {"technique": technique, "estimand": estimand, "n_paths": int(n), "se_without": float(se_without), "se_with": float(se_with),
           "se_ratio": float(se_without / se_with) if se_with > 0 else float("inf"), "variance_reduction_factor": vrf(se_without, se_with),
           "source": source}
    if df_without is not None:
        from src.ci_utils import vrf_ci
        out["variance_reduction_factor_ci"] = vrf_ci(se_without, df_without, se_with, df_with, tail)
    return out
