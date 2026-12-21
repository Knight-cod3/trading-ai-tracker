import numpy as np
from itertools import combinations
def pbo_cscv(M, n_splits=8):
    """Probability of Backtest Overfitting (Bailey, Borwein, Lopez de Prado, Zhu) by combinatorially symmetric cross-validation.
    M: (periods x trials) matrix of a performance measure per period. For every way of taking half the periods as 'in-sample', pick the best trial
    in-sample and see where it ranks out-of-sample; PBO = share of splits where that choice ends below the OOS median (logit <= 0)."""
    M = np.asarray(M, float); T, N = M.shape
    if N < 2: raise ValueError("need at least 2 trials")
    s = n_splits - (n_splits % 2); idx = np.array_split(np.arange(T), s); logits = []
    for comb in combinations(range(s), s // 2):
        tr = np.concatenate([idx[i] for i in comb]); te = np.concatenate([idx[i] for i in range(s) if i not in comb])
        best = int(np.nanargmax(np.nanmean(M[tr], 0))); oos = np.nanmean(M[te], 0)
        rank = (oos < oos[best]).sum() + 0.5 * ((oos == oos[best]).sum() - 1); w = (rank + 1) / (N + 1)
        logits.append(np.log(w / (1 - w)))
    L = np.array(logits); return dict(pbo=float((L <= 0).mean()), n_combinations=len(L), median_logit=float(np.median(L)))
