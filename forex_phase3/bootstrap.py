import numpy as np
def day_cluster_pvalue(hit, day, null=0.5, B=10000, seed=20261219):
    """One-sided p that mean(hit) > null, resampling whole DAYS (events on the same day are correlated). hit in {0,1} or any real series."""
    hit = np.asarray(hit, float); day = np.asarray(day)
    u, inv = np.unique(day, return_inverse=True); s = np.bincount(inv, hit); c = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed); n = len(u); idx = rng.integers(0, n, (B, n))
    means = s[idx].sum(1) / c[idx].sum(1)
    return float(((means <= null).sum() + 1) / (B + 1))
