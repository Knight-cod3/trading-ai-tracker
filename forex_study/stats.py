"""Family-wise inference: studentised max-t stationary bootstrap (Westfall-Young / White Reality-Check style).

Algorithm (pre-registration v1.2, section 'procedure'):
  1. Panel X[d,k] = net R of cell k on trading day d (NaN if no trade). Days are the unit of resampling.
  2. mean_k = nanmean over days; n_k = count of non-NaN.
  3. B stationary-bootstrap resamples of day indices (mean block length L, circular); for each, recompute mean*_k.
  4. se_k = std over b of mean*_k;  t_k = mean_k / se_k.
  5. Centre: t*_{b,k} = (mean*_{b,k} - mean_k) / se_k.  maxT_b = max_k t*_{b,k}.
  6. adjusted p_k = (1 + #{b: maxT_b >= t_k}) / (B + 1)   (one-sided, H0: mean_k <= 0, family-wise)
     unadjusted p_k = (1 + #{b: t*_{b,k} >= t_k}) / (B + 1);  BH q-values from the unadjusted p.
Cells with n_k < min_n are kept in the family count but cannot be significant (t = -inf).
"""
from __future__ import annotations
import numpy as np


def stationary_bootstrap_indices(D: int, B: int, mean_block: float, rng) -> np.ndarray:
    p = 1.0 / mean_block
    idx = np.empty((B, D), dtype=np.int32)
    idx[:, 0] = rng.integers(0, D, B)
    new = rng.random((B, D)) < p
    starts = rng.integers(0, D, (B, D))
    for t in range(1, D):
        idx[:, t] = np.where(new[:, t], starts[:, t], (idx[:, t - 1] + 1) % D)
    return idx


def bh_qvalues(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, float); m = len(p); order = np.argsort(p)
    q = np.empty(m); prev = 1.0
    for rank, i in zip(range(m, 0, -1), order[::-1]):
        prev = min(prev, p[i] * m / rank); q[i] = prev
    return q


def maxt_bootstrap(X: np.ndarray, B: int = 10000, mean_block: float = 5.0, min_n: int = 300, seed: int = 20261214,
                   chunk: int = 1000) -> dict:
    X = np.asarray(X, float); D, K = X.shape
    M = ~np.isnan(X); X0 = np.where(M, X, 0.0); Mf = M.astype(np.float64)
    n = M.sum(0); mean = np.where(n > 0, X0.sum(0) / np.maximum(n, 1), np.nan)
    rng = np.random.default_rng(seed)
    means_star = np.empty((B, K))
    for a in range(0, B, chunk):
        b = min(chunk, B - a)
        idx = stationary_bootstrap_indices(D, b, mean_block, rng)
        W = np.zeros((b, D))
        np.add.at(W, (np.repeat(np.arange(b), D), idx.ravel()), 1.0)
        num, den = W @ X0, W @ Mf
        means_star[a:a + b] = np.where(den > 0, num / np.maximum(den, 1e-12), mean[None, :])
    se = means_star.std(0, ddof=1)
    se = np.where(se > 0, se, np.nan)
    t = mean / se
    t = np.where((n >= min_n) & np.isfinite(t), t, -np.inf)
    tstar = (means_star - mean[None, :]) / se[None, :]
    tstar = np.where(np.isfinite(tstar), tstar, -np.inf)
    maxT = tstar.max(1)
    p_adj = (1 + (maxT[:, None] >= t[None, :]).sum(0)) / (B + 1)
    p_un = (1 + (tstar >= t[None, :]).sum(0)) / (B + 1)
    p_un = np.where(np.isfinite(t), p_un, 1.0); p_adj = np.where(np.isfinite(t), p_adj, 1.0)
    return {"n": n, "mean": mean, "se": se, "t": t, "p_unadj": p_un, "p_adj": p_adj, "q_bh": bh_qvalues(p_un)}
