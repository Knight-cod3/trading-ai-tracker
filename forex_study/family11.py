"""Family 11 event builder: models M1..M6 from the user's documents, M15 bars, outcome = side of the mid price 60 minutes after entry."""
import numpy as np, pandas as pd
from datetime import date, timedelta
from .sim import PIP, local_to_utc_minute
from .panel import _is_open_ny
from . import models11 as M
from . import trend_pullback as tp
WINS = {"ASIA_20-24": ("20:00", 16), "LONDON_02-05": ("02:00", 12), "NY_07-09": ("07:00", 8), "LCLOSE_10-12": ("10:00", 8)}

def build(b, pair, EV, d0: date, d1: date):
    pip = PIP[pair]; a = b.a; n = b.n
    mo = (a["bid_o"] + a["ask_o"]) / 2 / pip; mc = (a["bid_c"] + a["ask_c"]) / 2 / pip
    B = tp.bars_tf(a, b.t0, ("15min", "1D", "4h")); q = B["15min"]
    o, h, l, c = (q[x].values / pip for x in "ohlc"); s = q.s.values; atr = tp.atr(h, l, c, 14)
    # entry eligibility per bar k: the NEXT bar's start must be in a user window, weekday, away from news, and contiguous with bar k
    nxt = np.r_[s[1:], s[-1]]; ep = b.t0 + nxt
    ny = pd.to_datetime(ep * 60, unit="s", utc=True).tz_convert("America/New_York"); hr = ny.hour.values; wd = ny.weekday.values
    in_win = (hr >= 20) | ((hr >= 2) & (hr < 5)) | ((hr >= 7) & (hr < 9)) | ((hr >= 10) & (hr < 12))
    j = np.searchsorted(EV, ep); near = np.zeros(len(ep), bool)
    for dj in (-1, 0):
        jj = np.clip(j + dj, 0, len(EV) - 1); near |= np.abs(EV[jj] - ep) <= 30
    contiguous = (np.r_[s[1:], s[-1] + 99] - q.e.values) <= 15
    win_ok = in_win & (wd < 5) & ~near & contiguous
    starts = {w: [] for w in WINS}; lv = {w: ([], []) for w in WINS}; lv4 = {w: ([], []) for w in WINS}
    D1, H4 = B["1D"], B["4h"]; sh, sl = tp.fractals(H4.h.values, H4.l.values)
    d = d0
    while d <= d1:
        for w, (hhmm, nb) in WINS.items():
            u = local_to_utc_minute(d, hhmm)
            if u is None or not _is_open_ny(u): continue
            i = b.index_of(u)
            if i < 3000: continue
            starts[w].append(int(np.searchsorted(s, i)))
            jd = int(np.searchsorted(D1.e.values, i, side="left")) - 1
            lv[w][0].append(D1.h.values[jd] / pip if jd >= 1 else np.nan); lv[w][1].append(D1.l.values[jd] / pip if jd >= 1 else np.nan)
            jh = int(np.searchsorted(H4.e.values, i, side="left")) - 1; ih = np.flatnonzero(sh[:max(jh, 0)]); il = np.flatnonzero(sl[:max(jh, 0)])
            lv4[w][0].append(H4.h.values[ih[-1]] / pip if len(ih) else np.nan); lv4[w][1].append(H4.l.values[il[-1]] / pip if len(il) else np.nan)
        d += timedelta(days=1)
    ev = {"M1": M.m1_zone_return(o, h, l, c, atr, win_ok), "M2": M.m2_consolidation_fade(o, h, l, c, win_ok),
          "M3": M.m3_follow_through(o, h, l, c, win_ok), "M6": M.m6_compression_breakout(o, h, l, c, win_ok), "M4": [], "M5": []}
    for w, (hhmm, nb) in WINS.items():
        ev["M4"] += M.m4_orb_retest(o, h, l, c, starts[w], nb, win_ok)
        ev["M5"] += M.m5_level_retest(o, h, l, c, np.array(lv[w][0]), np.array(lv[w][1]), starts[w], nb, win_ok)
        ev["M5"] += M.m5_level_retest(o, h, l, c, np.array(lv4[w][0]), np.array(lv4[w][1]), starts[w], nb, win_ok)
    rows = []
    for m, lst in ev.items():
        for k, pred in set(lst):
            if k + 1 >= len(s) or not win_ok[k]: continue
            e = int(s[k + 1])
            if e + 60 >= n or np.isnan(mo[e]) or np.isnan(mc[e + 59]): continue
            net = mc[e + 59] - mo[e]
            if abs(net) < 3: continue
            day = pd.Timestamp((b.t0 + e) * 60, unit="s", tz="UTC").tz_convert("America/New_York").date()
            if not (d0 <= day <= d1): continue
            rows.append(dict(model=m, pair=pair, day=day, pred=int(pred), y=int(np.sign(net))))
    return pd.DataFrame(rows)
