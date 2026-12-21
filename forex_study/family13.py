"""Family 13 event builders: H1 15:00-NY reversal, H2 fix reversal >=6 pips, H3 fix events (tiers attached by the runner), H4 zone-return size/speed variants."""
import numpy as np, pandas as pd
from datetime import date, timedelta
from .sim import PIP
from .panel import _is_open_ny
from . import models10 as M10
from . import trend_pullback as tp
from .models13 import zone_return_variant

def _mid(b, pair):
    pip = PIP[pair]; a = b.a
    return (a["bid_o"] + a["ask_o"]) / 2 / pip, (a["bid_c"] + a["ask_c"]) / 2 / pip, pip

def build_h1(b, pair, d0: date, d1: date):
    """At 15:00 New York on weekdays: pre-move = mid(15:00)-mid(14:30); scale = mean |pre-move| at this hour over the previous 40 weekdays (>=20); event if |move| >= 1.5*scale.
    Call = reversal; outcome = sign(mid(15:30)-mid(15:00)), zero moves excluded."""
    mo, mc, pip = _mid(b, pair); n = b.n
    t = pd.to_datetime((b.t0 + np.arange(n)) * 60, unit="s", utc=True).tz_convert("America/New_York")
    idx = np.flatnonzero((t.hour.values == 15) & (t.minute.values == 0) & (t.weekday.values < 5) & (np.arange(n) >= 3000) & (np.arange(n) + 31 < n))
    idx = idx[~np.isnan(mo[idx]) & ~np.isnan(mo[idx - 30]) & ~np.isnan(mo[idx + 30])]
    df = pd.DataFrame(dict(day=t.date[idx], mv=mo[idx] - mo[idx - 30], fw=mo[idx + 30] - mo[idx]))
    df["scale"] = df.mv.abs().shift(1).rolling(40, min_periods=20).mean(); df = df.dropna(); df = df[(df.mv.abs() >= 1.5 * df.scale) & (df.fw != 0)]
    df = df[(df.day >= d0) & (df.day <= d1)]
    return pd.DataFrame(dict(model="H1", pair=pair, day=df.day.values, pred=-np.sign(df.mv.values).astype(int), y=np.sign(df.fw.values).astype(int)))

def fix_events(b, pair, d0: date, d1: date, min_move=3.0):
    """16:00-London fix: move = mid(fix)-mid(fix-30m); |move| >= min_move; outcome sign(mid(fix+30m)-mid(fix)), |fw| >= 1 pip. Call = reversal."""
    mo, mc, pip = _mid(b, pair); n = b.n; rows = []; d = d0
    while d <= d1:
        u = M10.london_fix_utc(d)
        if u.weekday() < 5 and _is_open_ny(u):
            i = b.index_of(u)
            if i >= 3000 and i + 31 < n and not np.isnan(mo[i]) and not np.isnan(mo[i - 30]) and not np.isnan(mo[i + 30]):
                mv = mo[i] - mo[i - 30]; fw = mo[i + 30] - mo[i]
                if abs(mv) >= min_move and abs(fw) >= 1: rows.append(dict(pair=pair, day=d, mv=mv, pred=-int(np.sign(mv)), y=int(np.sign(fw))))
        d += timedelta(days=1)
    return pd.DataFrame(rows)

def zone_events(b, pair, EV, d0: date, d1: date):
    """Zone-return events with departure size (ATR units) and speed. Returns rows with group labels: base, large (>=3 ATR), mid (1.5-3), fast (>=1.5 ATR within 1 bar), slow (base but not fast)."""
    mo, mc, pip = _mid(b, pair); n = b.n; B = tp.bars_tf(b.a, b.t0, ("15min",)); q = B["15min"]
    o, h, l, c = (q[x].values / pip for x in "ohlc"); s = q.s.values; atr = tp.atr(h, l, c, 14)
    nxt = np.r_[s[1:], s[-1]]; ep = b.t0 + nxt
    ny = pd.to_datetime(ep * 60, unit="s", utc=True).tz_convert("America/New_York"); hr = ny.hour.values; wd = ny.weekday.values
    in_win = (hr >= 20) | ((hr >= 2) & (hr < 5)) | ((hr >= 7) & (hr < 9)) | ((hr >= 10) & (hr < 12))
    j = np.searchsorted(EV, ep); near = np.zeros(len(ep), bool)
    for dj in (-1, 0):
        jj = np.clip(j + dj, 0, len(EV) - 1); near |= np.abs(EV[jj] - ep) <= 30
    contiguous = (np.r_[s[1:], s[-1] + 99] - q.e.values) <= 15
    win_ok = in_win & (wd < 5) & ~near & contiguous
    base = zone_return_variant(o, h, l, c, atr, win_ok, dep=1.5, nb=3); fast = zone_return_variant(o, h, l, c, atr, win_ok, dep=1.5, nb=1)
    fast_keys = {(k, p) for k, p, _ in fast}
    groups = {"base": [(k, p) for k, p, d in base], "large": [(k, p) for k, p, d in base if d >= 3.0], "mid": [(k, p) for k, p, d in base if d < 3.0],
              "fast": [(k, p) for k, p, d in fast], "slow": [(k, p) for k, p, d in base if (k, p) not in fast_keys]}
    rows = []
    for g, lst in groups.items():
        for k, pred in set(lst):
            if k + 1 >= len(s): continue
            e = int(s[k + 1])
            if e + 60 >= n or np.isnan(mo[e]) or np.isnan(mc[e + 59]): continue
            net = mc[e + 59] - mo[e]
            if abs(net) < 3: continue
            day = pd.Timestamp((b.t0 + e) * 60, unit="s", tz="UTC").tz_convert("America/New_York").date()
            if d0 <= day <= d1: rows.append(dict(model="H4", group=g, pair=pair, day=day, pred=int(pred), y=int(np.sign(net))))
    return pd.DataFrame(rows)
