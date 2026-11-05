"""Corporate gap (segment sum minus group EBITDA) as an empirical resampling model."""
import numpy as np


def annual_gaps(quarterly, n_paths, n_years, quarters_per_year, rng):
    """Annual gap = sum of quarters_per_year values resampled with replacement from the empirical quarterly gaps.
    Returns (n_paths, n_years)."""
    q = np.asarray(quarterly, dtype=float)
    idx = rng.integers(0, len(q), (n_paths, n_years, quarters_per_year))
    return q[idx].sum(axis=2)


def replace_gap(E, fixed_gap, gaps):
    """Group EBITDA paths with the fixed corporate gap swapped for simulated gaps."""
    return E + fixed_gap - gaps
