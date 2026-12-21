import numpy as np, pandas as pd
def walk_forward_splits(dates, test_freq="year", min_train_periods=2, embargo_days=0, expanding=True, window_periods=None):
    """Yield (name, train_index, test_index) in time order. Training uses only periods strictly before the test period, minus `embargo_days`
    before its start (purge for overlapping horizons). test_freq: 'year' or 'quarter'."""
    d = pd.to_datetime(pd.Series(dates)).reset_index(drop=True)
    per = d.dt.year if test_freq == "year" else d.dt.year * 10 + d.dt.quarter; periods = sorted(per.unique())
    for k in range(min_train_periods, len(periods)):
        te = np.flatnonzero(per == periods[k]); start = d.iloc[te].min() - pd.Timedelta(days=embargo_days)
        lo = periods[0] if expanding or window_periods is None else periods[max(0, k - window_periods)]
        tr = np.flatnonzero((per >= lo) & (per < periods[k]) & (d < start))
        if len(tr) and len(te): yield (str(periods[k]), tr, te)
def run_walk_forward(df, date_col, fit_predict, metric, **kw):
    """fit_predict(train_df, test_df) -> predictions for test_df; metric(test_df, predictions) -> float. Returns (fold table, summary)."""
    rows = []
    for name, tr, te in walk_forward_splits(df[date_col].values, **kw):
        a, b = df.iloc[tr], df.iloc[te]; assert pd.to_datetime(a[date_col]).max() < pd.to_datetime(b[date_col]).min()
        rows.append(dict(fold=name, n_train=len(a), n_test=len(b), metric=float(metric(b, fit_predict(a, b)))))
    T = pd.DataFrame(rows)
    return T, dict(folds=len(T), mean=float(T.metric.mean()) if len(T) else float("nan"), worst=float(T.metric.min()) if len(T) else float("nan"))
