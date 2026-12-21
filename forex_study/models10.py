"""Family 10 event builders (published-evidence models, downscaled). All inputs are mid-price minute arrays in PIPS unless noted."""
from __future__ import annotations
import numpy as np
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

LON = ZoneInfo("Europe/London"); UTC = ZoneInfo("UTC")

def london_fix_utc(d: date):
    """16:00 London local on date d -> UTC datetime."""
    return datetime.combine(d, time(16, 0), tzinfo=LON).astimezone(UTC)

def net_move(mid_o, mid_c, i, L):
    """Net move over window starting minute i of length L: close of last minute minus open of first. NaN if missing."""
    if i < 0 or i + L > len(mid_c): return np.nan
    return mid_c[i + L - 1] - mid_o[i]

def donchian_dir(h, l, c, j, n=20, recent=6):
    """H1 arrays; j = index of last COMPLETED bar. +1 if any of the last `recent` bars closed above the prior n-bar high,
    -1 if below the prior n-bar low, 0 if neither or both."""
    up = dn = False
    for k in range(j - recent + 1, j + 1):
        if k - n < 0: return 0
        if c[k] > h[k - n:k].max(): up = True
        if c[k] < l[k - n:k].min(): dn = True
    return 1 if up and not dn else -1 if dn and not up else 0

def first_round_touch(mh, ml, mc, i, L, spacing):
    """First minute m in [i+1, i+L) where the minute range crosses a multiple of `spacing` relative to the previous close.
    Returns (m, level, approach) with approach=+1 (from below) / -1 (from above), or None. Minutes that cross levels on both sides are skipped."""
    m0 = i + 1; m1 = min(i + L, len(mc))
    if m1 <= m0: return None
    pc = mc[m0 - 1:m1 - 1]; H = mh[m0:m1]; Lo = ml[m0:m1]
    up_lvl = (np.floor(pc / spacing) + 1) * spacing; dn_lvl = np.floor(pc / spacing) * spacing
    up = H >= up_lvl; dn = Lo <= dn_lvl
    ok = (up ^ dn) & ~np.isnan(pc) & ~np.isnan(H) & ~np.isnan(Lo)
    idx = np.flatnonzero(ok)
    if not len(idx): return None
    k = idx[0]
    return (m0 + k, up_lvl[k] if up[k] else dn_lvl[k], 1 if up[k] else -1)
