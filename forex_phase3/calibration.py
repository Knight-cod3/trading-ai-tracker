import numpy as np
def reliability_table(p, y, bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float); idx = np.minimum((p * bins).astype(int), bins - 1); rows = []
    for k in range(bins):
        m = idx == k
        if m.any(): rows.append(dict(bucket=f"{k / bins:.1f}-{(k + 1) / bins:.1f}", n=int(m.sum()), stated=float(p[m].mean()), realised=float(y[m].mean())))
    return rows
def ece(p, y, bins=10):
    """Expected calibration error: n-weighted mean |stated - realised| across probability buckets."""
    r = reliability_table(p, y, bins); n = sum(x["n"] for x in r)
    return float(sum(x["n"] * abs(x["stated"] - x["realised"]) for x in r) / n) if n else float("nan")
def brier_decomposition(p, y, bins=10):
    """Brier = reliability - resolution + uncertainty (Murphy). Low reliability term = well calibrated; high resolution = informative."""
    p = np.asarray(p, float); y = np.asarray(y, float); base = y.mean(); r = reliability_table(p, y, bins); n = len(p)
    rel = sum(x["n"] * (x["stated"] - x["realised"]) ** 2 for x in r) / n; res = sum(x["n"] * (x["realised"] - base) ** 2 for x in r) / n
    return dict(brier=float(((p - y) ** 2).mean()), reliability=float(rel), resolution=float(res), uncertainty=float(base * (1 - base)))
def fit_recalibrator(p, y, method="isotonic", min_n=300):
    """Fit on TRAINING-period predictions only; returns a function mapping raw probabilities to recalibrated ones. Refuses small samples."""
    p = np.asarray(p, float); y = np.asarray(y, float)
    if len(p) < min_n: raise ValueError(f"need at least {min_n} predictions to recalibrate (got {len(p)})")
    if method == "isotonic":
        from sklearn.isotonic import IsotonicRegression
        m = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(p, y); return lambda q: m.predict(np.asarray(q, float))
    if method == "platt":
        from sklearn.linear_model import LogisticRegression
        z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1); m = LogisticRegression(C=1e6).fit(z, y)
        return lambda q: m.predict_proba(np.log(np.clip(np.asarray(q, float), 1e-6, 1 - 1e-6) / (1 - np.clip(np.asarray(q, float), 1e-6, 1 - 1e-6))).reshape(-1, 1))[:, 1]
    raise ValueError("method must be isotonic or platt")
