"""Bar feed. Live data arrives as 1-minute bid/ask CSV files in the same format as the research data (a file-drop feed: any downloader or
broker export can write them). BarsView refuses to show anything that would not yet be known at `as_of`."""
from __future__ import annotations
import numpy as np
from datetime import datetime, timedelta, timezone
from forex_study.sim import PIP

class LookAheadError(RuntimeError): pass

def _floor_min(dt): return int(dt.timestamp() // 60)

class BarsView:
    """Mid-price accessors limited to what is known at as_of. A bar starting at minute m has its OPEN known at m, its high/low/close from m+1."""
    def __init__(self, bars, as_of: datetime):
        if as_of.tzinfo is None: raise ValueError("as_of must be timezone-aware")
        self.b, self.pair, self.pip, self.as_of = bars, bars.pair, PIP[bars.pair], as_of
        self.now_min = _floor_min(as_of); a = bars.a
        self._o = (a["bid_o"] + a["ask_o"]) / 2 / self.pip
        self._h = (a["bid_h"] + a["ask_h"]) / 2 / self.pip; self._l = (a["bid_l"] + a["ask_l"]) / 2 / self.pip; self._c = (a["bid_c"] + a["ask_c"]) / 2 / self.pip
    def index_of(self, utc_dt): return self.b.index_of(utc_dt)
    def _chk(self, i, full):
        if i < 0 or i >= self.b.n: raise IndexError(i)
        if self.b.t0 + i + (1 if full else 0) > self.now_min: raise LookAheadError(f"bar {i} not known at {self.as_of.isoformat()}")
    def open(self, i): self._chk(i, False); return self._o[i]
    def ohlc_range(self, i0, i1):
        """high, low, close arrays (pips) for bars i0..i1-1, all complete at as_of."""
        self._chk(i1 - 1, True); return self._h[i0:i1], self._l[i0:i1], self._c[i0:i1]
    def n_known(self): return max(0, min(self.b.n, self.now_min - self.b.t0 + 1))

def load_live(pair, paths, keep_days=130):
    """Load live/recent 1-minute bid/ask CSVs (columns time,bid_o..ask_c; UTC). Unlike the research loader this tolerates overlapping files (duplicates: the last row wins),
    keeps only the last `keep_days` days (the detectors look back 75 days) and has no holdout gate: live data after 2026-12-11 was never used in any test."""
    import pandas as pd
    from forex_study.bars import Bars
    from forex_study.sim import PRICE_KEYS
    df = pd.concat([pd.read_csv(p, parse_dates=["time"]) for p in paths], ignore_index=True)
    df = df.sort_values("time").drop_duplicates("time", keep="last")
    if keep_days: df = df[df.time >= df.time.max() - pd.Timedelta(days=keep_days)]
    mins = df.time.values.astype("datetime64[m]").astype("int64"); t0 = int(mins[0]); n = int(mins[-1] - t0 + 1); arrays = {}
    for k in PRICE_KEYS:
        arr = np.full(n, np.nan); arr[mins - t0] = df[k].values; arrays[k] = arr
    return Bars(pair, t0, arrays)

def feed_status(bars, as_of: datetime, stale_after_min=15):
    """Freshness of the feed: minutes since the last real bar at as_of (weekends/closes are not flagged as stale)."""
    ok = np.flatnonzero(~np.isnan(bars.a["bid_o"])); last = datetime.fromtimestamp((bars.t0 + int(ok[-1])) * 60, tz=timezone.utc) if len(ok) else None
    lag = (as_of - last).total_seconds() / 60 if last else None
    from forex_study.panel import _is_open_ny
    open_now = _is_open_ny(as_of)
    return dict(pair=bars.pair, last_bar_utc=last.isoformat() if last else None, lag_min=None if lag is None else round(lag, 1),
                market_open=bool(open_now), stale=bool(open_now and lag is not None and lag > stale_after_min))
