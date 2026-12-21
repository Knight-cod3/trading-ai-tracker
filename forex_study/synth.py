"""Synthetic minute bid/ask data for testing the study machinery (never used for conclusions)."""
from __future__ import annotations
import numpy as np, pandas as pd
from .bars import Bars

def gen_bars(start="2021-01-03", end="2023-12-31", seed=0, vol_pips=0.8, spread_pips=0.3, pip=1e-4, base=1.10,
             edge=None) -> Bars:
    """Driftless random-walk bars (4 sub-steps/minute). edge=(start_hhmm, end_hhmm, drift_pips_per_minute) adds a
    planted drift inside a New York clock window, so detection power can be tested."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, end, freq="min", tz="UTC")
    ny = idx.tz_convert("America/New_York")
    wd, mins = ny.weekday.values, ny.hour.values * 60 + ny.minute.values
    open_ = (wd <= 3) | ((wd == 4) & (mins < 17 * 60)) | ((wd == 6) & (mins >= 17 * 60))
    n_open = int(open_.sum())
    drift = np.zeros(len(idx))
    if edge:
        h1, h2, d = edge; a, b = [int(x[:2]) * 60 + int(x[3:]) for x in (h1, h2)]
        drift[(mins >= a) & (mins < b)] = d
    inc = rng.normal(0, vol_pips / 2, (n_open, 4)) + drift[open_][:, None] / 4
    path = base / pip + np.cumsum(inc.reshape(-1)).reshape(n_open, 4)    # in pips
    prev = np.concatenate([[base / pip], path[:-1, 3]])
    allp = np.column_stack([prev, path])
    o, h, l, c = allp[:, 0], allp.max(1), allp.min(1), allp[:, 4]
    arrays = {}
    half = spread_pips / 2
    for side, sgn in (("bid", -1), ("ask", 1)):
        for k, v in zip("ohlc", (o, h, l, c)):
            full = np.full(len(idx), np.nan); full[open_] = np.round((v + sgn * half) * pip, 5 if pip < 0.001 else 3)
            arrays[f"{side}_{k}"] = full
    return Bars("SYN", int(idx[0].value // 60_000_000_000), arrays)
