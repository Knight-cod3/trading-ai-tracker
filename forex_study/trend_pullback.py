"""H4 trend-pullback with H1 trigger (user's 'Forex strategy concept: testable draft'). Rule interpretations are listed in
preregistration/family8_*.md. Core functions take bar tables so they can be unit-tested on synthetic data."""
from __future__ import annotations
import numpy as np, pandas as pd
from .sim import PIP

P_DEFAULT = dict(ma=100, atr_n=14, leg_atr=2.0, depth_min=0.50, depth_max=0.79, stop_buf=0.25, max_stop_atr=2.5, rr=2.0,
                 max_hold_min=14400, close_in_zone=True, lookahead=480, time_mode="london", slippage=0.2, markup=0.7, use_time_filter=True, use_news_filter=True, news_min=30, fvg=False)

def bars_from_minutes(a, t0, pip):
    """Build D1 (17:00 NY roll), H4 (17:00-anchored), H1 (clock hour) mid-price bars. Columns: key,s,e,o,h,l,c (s/e = first/last valid minute index)."""
    n = len(a["bid_o"])
    mo = (a["bid_o"] + a["ask_o"]) / 2; mh = (a["bid_h"] + a["ask_h"]) / 2; ml = (a["bid_l"] + a["ask_l"]) / 2; mc = (a["bid_c"] + a["ask_c"]) / 2
    ok = ~np.isnan(mc); idx = np.flatnonzero(ok)
    ts = pd.to_datetime((t0 + idx) * 60, unit="s", utc=True).tz_convert("America/New_York").tz_localize(None)
    base = pd.DataFrame({"i": idx, "o": mo[idx], "h": mh[idx], "l": ml[idx], "c": mc[idx]}); sh = ts - pd.Timedelta(hours=17)
    out = {}
    for name, key in (("D1", sh.floor("D")), ("H4", sh.floor("4h")), ("H1", ts.floor("h"))):
        g = base.groupby(key.values)
        df = pd.DataFrame({"s": g.i.min(), "e": g.i.max(), "o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last()}).reset_index().rename(columns={"index": "key"})
        out[name] = df.sort_values("s").reset_index(drop=True)
    return out

def bars_tf(a, t0, freqs=("4h", "1h", "15min")):
    """Generic mid-price bars for each pandas freq, anchored so that 4h/1D buckets start at 17:00 NY (1h/15min are clock-aligned)."""
    mc = (a["bid_c"] + a["ask_c"]) / 2; mo = (a["bid_o"] + a["ask_o"]) / 2; mh = (a["bid_h"] + a["ask_h"]) / 2; ml = (a["bid_l"] + a["ask_l"]) / 2
    idx = np.flatnonzero(~np.isnan(mc))
    ts = pd.to_datetime((t0 + idx) * 60, unit="s", utc=True).tz_convert("America/New_York").tz_localize(None)
    base = pd.DataFrame({"i": idx, "o": mo[idx], "h": mh[idx], "l": ml[idx], "c": mc[idx]}); out = {}
    for f in freqs:
        key = (ts - pd.Timedelta(hours=17)).floor(f) if f in ("4h", "1D") else ts.floor(f)
        g = base.groupby(key.values)
        df = pd.DataFrame({"s": g.i.min(), "e": g.i.max(), "o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last()}).reset_index().rename(columns={"index": "key"})
        out[f] = df.sort_values("s").reset_index(drop=True)
    return out

def fractals(h, l):
    """3-bar swings. Returns boolean arrays swing_high[i], swing_low[i]; swing i is confirmed at the close of bar i+1."""
    sh = np.zeros(len(h), bool); sl = np.zeros(len(h), bool)
    sh[1:-1] = (h[1:-1] > h[:-2]) & (h[1:-1] > h[2:]); sl[1:-1] = (l[1:-1] < l[:-2]) & (l[1:-1] < l[2:])
    return sh, sl

def atr(h, l, c, n):
    pc = np.r_[c[0], c[:-1]]; tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    out = np.full(len(h), np.nan)
    if len(h) >= n: out[n - 1:] = np.convolve(tr, np.ones(n) / n, mode="valid")
    return out

def daily_bias(d1, ma):
    """bias[d] = +1/-1/0 using only days <= d (swing at i confirmed at day i+1)."""
    h, l, c = d1.h.values, d1.l.values, d1.c.values; n = len(c); sh, sl = fractals(h, l)
    sma = pd.Series(c).rolling(ma).mean().values; bias = np.zeros(n, int); lows = []; highs = []
    for d in range(n):
        i = d - 1
        if i >= 1:
            if sl[i]: lows.append(l[i])
            if sh[i]: highs.append(h[i])
        if np.isnan(sma[d]): continue
        if c[d] > sma[d] and len(lows) >= 2 and lows[-1] > lows[-2]: bias[d] = 1
        elif c[d] < sma[d] and len(highs) >= 2 and highs[-1] < highs[-2]: bias[d] = -1
    return bias

def find_legs(h4, p):
    """Impulse legs on H4 between two confirmed swings. Returns list of dict(dir,conf_e,L,H,t_ext,atr)."""
    h, l, c = h4.h.values, h4.l.values, h4.c.values; A = atr(h, l, c, p["atr_n"]); sh, sl = fractals(h, l); legs = []
    last_sl = None; last_sh = None
    for j in range(2, len(h)):
        i = j - 1
        if sl[i]: last_sl = i
        if sh[i]: last_sh = i
        if np.isnan(A[j]): continue
        if sh[i] and last_sl is not None and last_sl < i and h[i] - l[last_sl] >= p["leg_atr"] * A[j]:
            legs.append(dict(dir=1, conf_e=int(h4.e[j]), L=l[last_sl], H=h[i], t_start=int(h4.s[i]), atr=A[j]))  # t_start = time of leg END (the swing that begins the pullback)
        if sl[i] and last_sh is not None and last_sh < i and h[last_sh] - l[i] >= p["leg_atr"] * A[j]:
            legs.append(dict(dir=-1, conf_e=int(h4.e[j]), L=l[i], H=h[last_sh], t_start=int(h4.s[i]), atr=A[j]))
    return legs

def find_candidates(d1, h4, h1, p):
    """Return trigger candidates: dict(dir, k (trigger H1 bar), entry_idx (first minute of next H1 bar), ext, atr, leg_L, leg_H)."""
    bias = daily_bias(d1, p["ma"]); legs = find_legs(h4, p); H1h, H1l, H1c = h1.h.values, h1.l.values, h1.c.values
    sh1, sl1 = fractals(H1h, H1l); n = len(h1); cands = []
    d_e = d1.e.values; h1_e = h1.e.values; h1_s = h1.s.values
    dix = np.searchsorted(d_e, h1_e, side="right") - 1          # last completed daily bar for each H1 bar
    for dr in (1, -1):
        L_ = [g for g in legs if g["dir"] == dr]
        for gi, g in enumerate(L_):
            nxt = L_[gi + 1]["conf_e"] if gi + 1 < len(L_) else 10**12
            k0 = int(np.searchsorted(h1_s, g["conf_e"], side="right"))
            ext = np.inf if dr == 1 else -np.inf; last_sw = None
            rng = g["H"] - g["L"]
            for k in range(k0, min(n - 1, k0 + p["lookahead"])):
                if h1_e[k] >= nxt: break
                # update extreme with this bar
                ext = min(ext, H1l[k]) if dr == 1 else max(ext, H1h[k])
                depth = (g["H"] - ext) / rng if dr == 1 else (ext - g["L"]) / rng   # retrace as fraction of the leg
                if depth > p["depth_max"] or depth >= 1.0: break
                # most recent confirmed minor swing after the leg's start (i <= k-2)
                sw = sh1 if dr == 1 else sl1; cand = None
                for i in range(k - 2, 0, -1):
                    if h1_s[i] < g["t_start"]: break
                    if sw[i]: cand = i; break
                if cand is None: continue
                ms = H1h[cand] if dr == 1 else H1l[cand]
                if dix[k] < 0 or bias[dix[k]] != dr: continue
                if depth < p["depth_min"]: continue
                z_top = (g["H"] - p["depth_min"] * rng) if dr == 1 else (g["L"] + p["depth_min"] * rng)
                z_bot = (g["H"] - p["depth_max"] * rng) if dr == 1 else (g["L"] + p["depth_max"] * rng)
                cl = H1c[k]
                inside = (z_bot <= cl <= z_top) if dr == 1 else (z_top <= cl <= z_bot)
                broke = (cl > ms) if dr == 1 else (cl < ms)
                if not ((inside or not p["close_in_zone"]) and broke): continue
                if p["fvg"]:
                    if k < 2: continue
                    gap = (H1l[k] > H1h[k - 2]) if dr == 1 else (H1h[k] < H1l[k - 2])
                    if not gap: continue
                cands.append(dict(dir=dr, k=k, entry_idx=int(h1_s[k + 1]), ext=ext, atr=g["atr"], leg_L=g["L"], leg_H=g["H"], depth=depth))
                break                                             # one trade per leg
    cands.sort(key=lambda x: x["entry_idx"]); return cands

def session_ok(entry_epoch_min, ev_nominal_min, p):
    """Time/news/Friday filters on the entry minute (UTC epoch minutes)."""
    ts = pd.Timestamp(entry_epoch_min * 60, unit="s", tz="UTC")
    if p["use_time_filter"] and p["time_mode"] == "windows":
        ny = ts.tz_convert("America/New_York"); h = ny.hour + ny.minute / 60
        if ny.weekday() >= 5: return False
        if not (h >= 20 or 2 <= h < 5 or 7 <= h < 9 or 10 <= h < 12): return False
    elif p["use_time_filter"]:
        lon = ts.tz_convert("Europe/London")
        if not (7 <= lon.hour < 16): return False
        ny = ts.tz_convert("America/New_York")
        if ny.weekday() == 4 and ny.hour >= 12: return False
        if ny.weekday() >= 5: return False
    if p["use_news_filter"] and len(ev_nominal_min):
        j = np.searchsorted(ev_nominal_min, entry_epoch_min)
        for q in (j - 1, j):
            if 0 <= q < len(ev_nominal_min) and abs(ev_nominal_min[q] - entry_epoch_min) <= p["news_min"]: return False
    return True

def sim_trade(a, e, direction, ext_price_pips_unit, atr_price, pip, p):
    """a: raw bid/ask arrays; e: entry minute idx; ext_price: pullback extreme as PRICE (mid). Returns dict or None (skipped)."""
    pad = p["markup"] / 2 * pip; sl = p["slippage"] * pip; n = len(a["bid_o"])
    buf = p["stop_buf"] * atr_price
    if direction == 1:
        entry = a["ask_o"][e] + pad + sl; stop = ext_price_pips_unit - buf; risk = entry - stop
    else:
        entry = a["bid_o"][e] - pad - sl; stop = ext_price_pips_unit + buf; risk = stop - entry
    if not np.isfinite(entry) or risk <= 0 or risk > p["max_stop_atr"] * atr_price: return None
    tgt = entry + direction * p["rr"] * risk; end = min(n, e + p["max_hold_min"]); lo = e
    while lo < end:
        hi = min(end, lo + 2880)
        if direction == 1:
            ph = a["bid_h"][lo:hi] - pad; pl = a["bid_l"][lo:hi] - pad; po = a["bid_o"][lo:hi] - pad
            hit_s = pl <= stop; hit_t = ph >= tgt
        else:
            ph = a["ask_h"][lo:hi] + pad; pl = a["ask_l"][lo:hi] + pad; po = a["ask_o"][lo:hi] + pad
            hit_s = ph >= stop; hit_t = pl <= tgt
        hs = np.flatnonzero(hit_s); ht = np.flatnonzero(hit_t); fs = hs[0] if len(hs) else 10**9; ft = ht[0] if len(ht) else 10**9
        if fs < 10**9 or ft < 10**9:
            if fs <= ft:                                           # stop first, or same minute (ambiguous -> loss)
                gapf = min(stop, po[fs]) if direction == 1 else max(stop, po[fs])
                px = gapf - direction * sl; code = 2 if fs == ft else -1
            else: px = tgt; code = 1
            return dict(entry_idx=e, exit_idx=lo + (min(fs, ft)), dir=direction, risk_pips=risk / pip, r=(px - entry) * direction / risk, code=code)
        lo = hi
    c = a["bid_c"][end - 1] - pad if direction == 1 else a["ask_c"][end - 1] + pad
    if not np.isfinite(c): return None
    px = c - direction * sl
    return dict(entry_idx=e, exit_idx=end - 1, dir=direction, risk_pips=risk / pip, r=(px - entry) * direction / risk, code=0)
