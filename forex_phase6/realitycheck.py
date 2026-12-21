"""White's Reality Check (day-resampled): is the BEST of many tracked rules better than zero once we account for having looked at all of them?
Input: dict rule -> pandas Series of per-event excess values (hit-0.5, or net pips) indexed by day. Returns the family-wise p-value for 'the best rule has a real edge'."""
from __future__ import annotations
import numpy as np, pandas as pd
def reality_check(series: dict, B=5000, seed=20261220, min_events=30):
    keep = {k: v for k, v in series.items() if len(v) >= min_events}
    if not keep: return dict(p=None, n_rules=0, best=None, note="no rule has enough events yet")
    days = sorted(set().union(*[set(v.index) for v in keep.values()])); ix = {d: i for i, d in enumerate(days)}; D = len(days)
    S = np.zeros((D, len(keep))); C = np.zeros((D, len(keep)))
    for j, v in enumerate(keep.values()):
        for d, x in v.items(): S[ix[d], j] += x; C[ix[d], j] += 1
    n = C.sum(0); mean = S.sum(0) / n; stat = np.sqrt(n) * mean; rng = np.random.default_rng(seed); mx = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, D, D); mb = S[idx].sum(0) / np.maximum(C[idx].sum(0), 1)
        mx[b] = np.max(np.sqrt(n) * (mb - mean))              # recentred at the observed mean: the null is 'no rule has an edge'
    names = list(keep); best = int(np.argmax(stat))
    return dict(p=float((mx >= stat[best]).mean()), n_rules=len(keep), best=names[best], best_mean=float(mean[best]), best_n=int(n[best]))
