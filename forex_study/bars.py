"""Load 1-minute bid/ask CSVs into dense minute-indexed arrays (NaN = missing minute)."""
from __future__ import annotations
import numpy as np, pandas as pd
from .sim import PRICE_KEYS

class Bars:
    def __init__(self, pair, t0_min, arrays):
        self.pair, self.t0, self.a = pair, int(t0_min), arrays
        self.n = len(arrays["bid_o"])
    def index_of(self, utc_dt):
        m = int(utc_dt.timestamp() // 60) - self.t0
        return m if 0 <= m < self.n else -1

# Pre-registered split boundaries (New York calendar date of the bar). The holdout cannot be loaded by accident.
STAGE_LAST_NY_DATE = {"development": "2023-12-31", "validation": "2025-06-30", "holdout": None}

def load_pair(pair, paths, stage="development", unlock_holdout=False) -> Bars:
    """Load 1-minute bid/ask CSVs up to the end of `stage`. 'holdout' (all later data) additionally requires
    unlock_holdout=True, which the study runner may only pass after explicit user approval."""
    if stage not in STAGE_LAST_NY_DATE:
        raise ValueError(f"stage must be one of {list(STAGE_LAST_NY_DATE)}")
    if stage == "holdout" and not unlock_holdout:
        raise PermissionError("The sealed holdout may only be loaded with unlock_holdout=True after user approval")
    df = pd.concat([pd.read_csv(p, parse_dates=["time"]) for p in paths], ignore_index=True).sort_values("time")
    last = STAGE_LAST_NY_DATE[stage]
    if last is not None:
        ny_date = df.time.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.date.astype(str)
        df = df[ny_date <= last]
        if df.empty:
            raise ValueError("no rows at or before the stage end")
    if df.time.duplicated().any():
        raise ValueError("duplicate timestamps")
    mins = df.time.values.astype("datetime64[m]").astype("int64")
    t0 = int(mins[0]); n = int(mins[-1] - t0 + 1)
    arrays = {}
    for k in PRICE_KEYS:
        arr = np.full(n, np.nan); arr[mins - t0] = df[k].values; arrays[k] = arr
    return Bars(pair, t0, arrays)
