"""Family 10: build (prediction, outcome) rows for models A1, A2, B, C, D for one pair."""
import numpy as np, pandas as pd
from datetime import date, timedelta
from .sim import PIP, local_to_utc_minute
from .panel import _is_open_ny
from . import models10 as M
from . import trend_pullback as tp
WINS = {"ASIA_20-24": ("20:00", 240), "LONDON_02-05": ("02:00", 180), "NY_07-09": ("07:00", 120), "LCLOSE_10-12": ("10:00", 120)}

def build(b, pair, d0: date, d1: date):
    pip = PIP[pair]; a = b.a; n = b.n
    mo = (a["bid_o"] + a["ask_o"]) / 2 / pip; mc = (a["bid_c"] + a["ask_c"]) / 2 / pip
    mh = (a["bid_h"] + a["ask_h"]) / 2 / pip; ml = (a["bid_l"] + a["ask_l"]) / 2 / pip
    H1 = tp.bars_tf(a, b.t0, ("1h",))["1h"]; h1h, h1l, h1c, h1e = H1.h.values / pip, H1.l.values / pip, H1.c.values / pip, H1.e.values
    rows = []; d = d0
    while d <= d1:
        for wn, (hhmm, L) in WINS.items():
            u = local_to_utc_minute(d, hhmm)
            if u is None or not _is_open_ny(u): continue
            i = b.index_of(u)
            if i < 3000 or i + L + 40 >= n or np.isnan(mo[i]): continue
            net = M.net_move(mo, mc, i, L)
            # A1 / A2: home-hours drift
            if not np.isnan(net) and abs(net) >= 5:
                if wn == "LONDON_02-05" and pair in ("EURUSD", "GBPUSD"): rows.append(dict(model="A1", pair=pair, day=d, win=wn, pred=-1, y=int(np.sign(net))))
                if wn == "ASIA_20-24" and pair == "USDJPY": rows.append(dict(model="A2", pair=pair, day=d, win=wn, pred=1, y=int(np.sign(net))))
                # D: Donchian state at window start -> window direction
                j = int(np.searchsorted(h1e, i, side="left")) - 1
                if j >= 30:
                    dd = M.donchian_dir(h1h, h1l, h1c, j)
                    if dd != 0: rows.append(dict(model="D", pair=pair, day=d, win=wn, pred=dd, y=int(np.sign(net))))
            # B: first round-number touch in window, bounce vs break over next 30 min
            t = M.first_round_touch(mh, ml, mc, i, L, 50.0)
            if t is not None and t[0] + 30 < n:
                m, lvl, ap = t; diff = mc[m + 30] - lvl
                if not np.isnan(diff) and abs(diff) >= 2: rows.append(dict(model="B", pair=pair, day=d, win=wn, pred=-ap, y=int(np.sign(diff))))
        # C: 16:00 London fix, reverse the prior 30 minutes
        u = M.london_fix_utc(d)
        if u.weekday() < 5 and _is_open_ny(u):
            i = b.index_of(u)
            if i >= 3000 and i + 31 < n and not np.isnan(mo[i]) and not np.isnan(mo[i - 30]) and not np.isnan(mo[i + 30]):
                mv = mo[i] - mo[i - 30]; fw = mo[i + 30] - mo[i]
                if abs(mv) >= 3 and abs(fw) >= 1: rows.append(dict(model="C", pair=pair, day=d, win="FIX", pred=-int(np.sign(mv)), y=int(np.sign(fw))))
        d += timedelta(days=1)
    return pd.DataFrame(rows)
