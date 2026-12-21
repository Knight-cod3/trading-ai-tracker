import numpy as np
from scipy.stats import norm
def bonferroni(p):
    p = np.asarray(p, float); return np.minimum(1.0, p * len(p))
def holm(p):
    """Holm step-down adjusted p-values (controls family-wise error; uniformly more powerful than Bonferroni)."""
    p = np.asarray(p, float); m = len(p); o = np.argsort(p); adj = np.empty(m); run = 0.0
    for r, i in enumerate(o):
        run = max(run, (m - r) * p[i]); adj[i] = min(1.0, run)
    return adj
def bh_qvalues(p):
    p = np.asarray(p, float); m = len(p); o = np.argsort(p); q = np.empty(m); prev = 1.0
    for rank, i in zip(range(m, 0, -1), o[::-1]):
        prev = min(prev, p[i] * m / rank); q[i] = prev
    return q
def expected_max_z(n_trials: int) -> float:
    """Expected maximum of n independent standard-normal test statistics (Bailey & Lopez de Prado approximation): what the BEST of n pure-noise tests typically looks like."""
    if n_trials <= 1: return 0.0
    g = 0.5772156649
    return float((1 - g) * norm.ppf(1 - 1 / n_trials) + g * norm.ppf(1 - 1 / (n_trials * np.e)))
