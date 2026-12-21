"""Conditional entry rules for family 2 (pre-open information -> direction and/or entry time).

Look-ahead rules: every decision uses only bars strictly BEFORE the entry bar. Range/drift are measured on
mid prices ((bid+ask)/2) over the observation window O = [o_start, t0). A breakout is detected on the CLOSE of
minute m, and the trade enters at the first available bar after m.
"""
from __future__ import annotations
import itertools
from dataclasses import dataclass
from datetime import date, timedelta
import numpy as np
from .sim import PIP, TARGET, STOP, AMBIGUOUS, TIMEOUT, DISCARD, simulate_cell, resolve_entry_idx, local_to_utc_minute
from .panel import _is_open_ny

MIN_RANGE_PIPS = 5.0
MIN_O_COVERAGE = 0.5          # observation window must have bars for at least half of its minutes
POST_EXIT_MINUTES = 120       # longest horizon, used for the news-exclusion window


@dataclass(frozen=True)
class Hyp:
    hid: str
    rule: str            # 'drift' | 'range'
    variant: str         # drift: 'cont'|'rev' ; range: 'break'|'fade'
    o_start: str         # HH:MM New York clock
    o_day_offset: int    # 0 = same calendar day as t0, -1 = previous evening
    t0: str
    window: int          # minutes after t0 in which a breakout may be detected (range rule only)


HYPS = {h.hid: h for h in (
    Hyp("D_LON_C", "drift", "cont", "02:00", 0, "03:00", 0), Hyp("D_LON_R", "drift", "rev", "02:00", 0, "03:00", 0),
    Hyp("D_NY_C", "drift", "cont", "07:00", 0, "08:00", 0), Hyp("D_NY_R", "drift", "rev", "07:00", 0, "08:00", 0),
    Hyp("D_LC_C", "drift", "cont", "03:00", 0, "10:00", 0), Hyp("D_LC_R", "drift", "rev", "03:00", 0, "10:00", 0),
    Hyp("B_LON_B", "range", "break", "02:00", 0, "03:00", 60), Hyp("B_LON_F", "range", "fade", "02:00", 0, "03:00", 60),
    Hyp("B_NY_B", "range", "break", "07:00", 0, "08:00", 60), Hyp("B_NY_F", "range", "fade", "07:00", 0, "08:00", 60),
    Hyp("B_ASL_B", "range", "break", "19:00", -1, "03:00", 120), Hyp("B_ASL_F", "range", "fade", "19:00", -1, "03:00", 120),
)}


def mids(a):
    return {"o": (a["bid_o"] + a["ask_o"]) / 2, "h": (a["bid_h"] + a["ask_h"]) / 2,
            "l": (a["bid_l"] + a["ask_l"]) / 2, "c": (a["bid_c"] + a["ask_c"]) / 2}


def decide(m: dict, iS: int, i0: int, hyp: Hyp, pip: float):
    """Return (nominal_entry_idx, direction +1/-1) or None. Pure function of arrays (unit-testable)."""
    if i0 <= iS:
        return None
    seg_o, seg_h, seg_l, seg_c = (m[k][iS:i0] for k in "ohlc")
    valid = ~np.isnan(seg_c)
    if valid.sum() < MIN_O_COVERAGE * (i0 - iS):
        return None
    if hyp.rule == "drift":
        first = seg_o[valid][0]; last = seg_c[valid][-1]
        ret = round((last - first) / pip, 6)
        if ret == 0:
            return None
        d = 1 if ret > 0 else -1
        return i0, (d if hyp.variant == "cont" else -d)
    hi, lo = np.nanmax(seg_h), np.nanmin(seg_l)
    if round((hi - lo) / pip, 6) < MIN_RANGE_PIPS:
        return None
    n = len(m["c"])
    end = min(i0 + hyp.window, n)
    mc = m["c"][i0:end]
    with np.errstate(invalid="ignore"):
        up = np.round((mc - hi) / pip, 6) > 0
        dn = np.round((mc - lo) / pip, 6) < 0
    hit = up | dn
    if not hit.any():
        return None
    k = int(hit.argmax())
    bd = 1 if up[k] else -1
    return i0 + k + 1, (bd if hyp.variant == "break" else -bd)


def entries_for(bars, pair, hyp: Hyp, d0: date, d1: date, events_min: np.ndarray | None = None):
    """Per-day decisions. Returns dict of arrays: ord (date ordinal), idx (resolved entry row or -1), dir, news (bool)."""
    pip = PIP[pair]; m = mids(bars.a)
    out = {"ord": [], "idx": [], "dir": [], "news": []}
    d = d0
    while d <= d1:
        t0u = local_to_utc_minute(d, hyp.t0); osu = local_to_utc_minute(d + timedelta(days=hyp.o_day_offset), hyp.o_start)
        d += timedelta(days=1)
        if t0u is None or osu is None or not _is_open_ny(t0u) or not _is_open_ny(osu):
            continue
        i0, iS = bars.index_of(t0u), bars.index_of(osu)
        if i0 < 0 or iS < 0:
            continue
        r = decide(m, iS, i0, hyp, pip)
        if r is None:
            continue
        nominal, direction = r
        news = False
        if events_min is not None and len(events_min):
            lo_m = int(osu.timestamp() // 60); hi_m = int(t0u.timestamp() // 60) + hyp.window + POST_EXIT_MINUTES
            j = np.searchsorted(events_min, lo_m)
            news = bool(j < len(events_min) and events_min[j] <= hi_m)
        out["ord"].append((d - timedelta(days=1)).toordinal()); out["idx"].append(nominal); out["dir"].append(direction); out["news"].append(news)
    return {k: np.array(v) for k, v in out.items()}


def simulate_mixed(a, idx, dirs, T, S, H, pip, markup, slippage, target_extra=0.0):
    """Simulate trades whose direction differs per trade. Returns (net_r primary, outcome codes)."""
    net = np.full(len(idx), np.nan); oc = np.full(len(idx), DISCARD, dtype=np.int8)
    for dv, name in ((1, "long"), (-1, "short")):
        sel = dirs == dv
        if sel.any():
            r = simulate_cell(a, idx[sel], name, T, S, H, pip, markup, slippage_pips=slippage, target_extra_pips=target_extra)
            net[sel] = r.net_r["primary"]; oc[sel] = r.outcome
    return net, oc


def build_panel_cond(bars, pair, hyp_ids, targets, stops, horizons, markup_pips, d0, d1, events_min=None,
                     news_mode="exclude", slippage_pips=0.2):
    """news_mode: 'exclude' (primary: days with a Tier-1 event in the window are dropped), 'only', or 'all'."""
    if news_mode not in ("exclude", "only", "all"):
        raise ValueError(news_mode)
    ords = np.arange(d0.toordinal(), d1.toordinal() + 1); row = {o: i for i, o in enumerate(ords)}
    keys, cols, codes = [], [], {}
    for hid in hyp_ids:
        e = entries_for(bars, pair, HYPS[hid], d0, d1, events_min)
        if len(e["ord"]) == 0:
            sel = np.zeros(0, bool)
        else:
            sel = np.ones(len(e["ord"]), bool) if news_mode == "all" else (~e["news"] if news_mode == "exclude" else e["news"])
        ords_s, nominal, dirs = e["ord"][sel], e["idx"][sel], e["dir"][sel]
        idx = resolve_entry_idx(bars.a, nominal) if len(nominal) else nominal
        rows = np.array([row[o] for o in ords_s], dtype=np.int64)
        for T, S, H in itertools.product(targets, stops, horizons):
            net, oc = simulate_mixed(bars.a, idx, dirs, T, S, H, PIP[pair], markup_pips, slippage_pips) if len(idx) else (np.zeros(0), np.zeros(0, np.int8))
            col = np.full(len(ords), np.nan); col[rows] = net
            c2 = np.full(len(ords), 9, dtype=np.int8); c2[rows] = oc
            k = (pair, hid, T, S, H); keys.append(k); cols.append(col); codes[k] = c2
    return ords, keys, np.column_stack(cols), codes
