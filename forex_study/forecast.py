"""Window move-size forecast (Family 6 model, frozen version). Features use only information available before the window opens."""
from __future__ import annotations
import numpy as np, pandas as pd
from datetime import date, timedelta
from .sim import PIP, local_to_utc_minute
from .panel import _is_open_ny

WIN = {"A2L_03-08": ("03:00", 300), "LONDON_02-05": ("02:00", 180), "NY_07-09": ("07:00", 120), "LCLOSE_10-12": ("10:00", 120)}
PAIRS = ["EURUSD", "GBPUSD", "USDJPY"]
MODEL_KW = dict(max_depth=3, learning_rate=0.05, max_iter=120, min_samples_leaf=60)

def build_features(b, pair, EV, d_start, d_end, live_date=None):
    """One row per (window, day). Outcome columns are NaN when the window is not finished (live_date only)."""
    a = b.a; pip = PIP[pair]; n = b.n
    mo = (a["bid_o"] + a["ask_o"]) / 2 / pip; mc = (a["bid_c"] + a["ask_c"]) / 2 / pip
    mh = (a["bid_h"] + a["ask_h"]) / 2 / pip; ml = (a["bid_l"] + a["ask_l"]) / 2 / pip
    def at(i):
        for k in range(6):
            if 0 <= i + k < n and not np.isnan(mo[i + k]): return mo[i + k]
        return np.nan
    def rng_(i, L):
        if i < 0 or i + L > n: return np.nan
        h = mh[i:i + L]; l = ml[i:i + L]
        return np.nanmax(h) - np.nanmin(l) if not np.isnan(h).all() else np.nan
    days = [d_start + timedelta(days=k) for k in range((d_end - d_start).days + 1)]
    rows = []
    for wn, (s, L) in WIN.items():
        raw = []
        for d in days:
            u = local_to_utc_minute(d, s)
            if u is None or not _is_open_ny(u): continue
            i = b.index_of(u)
            if i < 1500: continue
            o = at(i)
            if np.isnan(o): continue
            live = (live_date is not None and d == live_date)
            if i + L > n or live and i + L >= n:
                if not live: continue
                net = np.nan; rg = np.nan
            else:
                c = mc[i:i + L]
                if np.isnan(c).mean() > 0.2:
                    if not live: continue
                    net = np.nan; rg = np.nan
                else:
                    net = c[~np.isnan(c)][-1] - o; rg = rng_(i, L)
            raw.append(dict(d=d, i=i, o=o, net=net, rng=rg))
        R = pd.DataFrame(raw)
        if R.empty: continue
        R["scale"] = R.rng.shift(1).rolling(20, min_periods=10).mean()
        for r in R.itertuples():
            if np.isnan(r.scale): continue
            if np.isnan(r.rng) and not (live_date is not None and r.d == live_date): continue
            i = r.i; o = r.o; sc = r.scale
            p2, p6, p24, p48 = at(i - 120), at(i - 360), at(i - 1440), at(i - 2880)
            hi5 = np.nanmax(mh[max(0, i - 7200):i]); lo5 = np.nanmin(ml[max(0, i - 7200):i]); m20 = np.nanmean(mc[max(0, i - 28800):i:60])
            j = np.searchsorted(EV, b.t0 + i); nw = int(j < len(EV) and EV[j] <= b.t0 + i + L); nb = int(np.any((EV >= b.t0 + i - 360) & (EV < b.t0 + i)))
            lvl = (o % 50) / 50
            rows.append(dict(pair=pair, win=wn, d=r.d, year=r.d.year, net=r.net / sc, rng=r.rng / sc, netp=r.net, rngp=r.rng, scale=sc,
                f_ret2=(o - p2) / sc, f_ret6=(o - p6) / sc, f_ret24=(o - p24) / sc, f_ret48=(o - p48) / sc,
                f_r1=rng_(i - 60, 60) / sc, f_r6=rng_(i - 360, 360) / sc, f_r24=rng_(i - 1440, 1440) / sc,
                f_pos5=(o - lo5) / max(hi5 - lo5, 1e-9), f_dev20=(o - m20) / sc, f_news_in=nw, f_news_prior=nb, f_round=min(lvl, 1 - lvl),
                f_mon=int(r.d.weekday() == 0), f_tue=int(r.d.weekday() == 1), f_wed=int(r.d.weekday() == 2), f_thu=int(r.d.weekday() == 3)))
    return pd.DataFrame(rows)

def feature_cols(D): return [c for c in D.columns if c.startswith("f_")]
