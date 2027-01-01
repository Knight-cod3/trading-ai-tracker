"""Rule library: every model from Families 8-13 as a live shadow rule. Detectors see ONLY data known at as_of (complete minutes; higher-timeframe bars only once finished),
and each signal carries a scoring spec identical to the research outcome definition. Verified against the research builders (scripts/phase5_library_check.py).
Tiers: 'promising' = passed a pre-registered test; 'unstable' = passed but faded; 'control' = failed its test (tracked as a control, claimed rate = 50%)."""
from __future__ import annotations
import numpy as np, pandas as pd
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, date
from zoneinfo import ZoneInfo
from forex_study import models10 as M10, models11 as M11, trend_pullback as tp
from forex_study.bars import Bars
from forex_study.sim import PIP, local_to_utc_minute
from forex_study.panel import _is_open_ny
from .signals import RULES as _BASE, fix_reversal_signal, reversal_1500_signal, decision_time_fix, decision_time_1500
from .feed import BarsView

TAIL_DAYS = 75
W10 = {"ASIA_20-24": ("20:00", 240), "LONDON_02-05": ("02:00", 180), "NY_07-09": ("07:00", 120), "LCLOSE_10-12": ("10:00", 120)}
W11 = {"ASIA_20-24": ("20:00", 16), "LONDON_02-05": ("02:00", 12), "NY_07-09": ("07:00", 8), "LCLOSE_10-12": ("10:00", 8)}
P8 = dict(tp.P_DEFAULT, close_in_zone=False, lookahead=96, time_mode="windows", max_hold_min=480)

@dataclass(frozen=True)
class RuleDef:
    id: str; family: str; label: str; tier: str; claimed: float; horizon: int; needs_calendar: bool = False; hyp_id: str = ""; hyp_version: int = 1

def _r(id, fam, label, tier, claimed, horizon, cal=False, hyp="", ver=1): return RuleDef(id, fam, label, tier, claimed, horizon, cal, hyp, ver)
LIB = {r.id: r for r in [
    _r("fix_reversal", "F10-C", "London 4 PM fix reversal (>=3 pips, 30m/30m)", "promising", 0.53, 30, False, "H-002", 2),
    _r("reversal_1500", "F13-H1", "15:00 NY reversal after a >=1.5x typical 30-min move", "promising", 0.54, 30, False, "H-014", 1),
    _r("fix15", "F12-V1", "London 4 PM fix reversal, 15m/15m variant", "control", 0.50, 15),
    _r("A1_london_home_hours", "F10-A1", "EUR/GBP depreciate in London hours (call down, 02:00-05:00 NY)", "control", 0.50, 180),
    _r("A2_asia_home_hours", "F10-A2", "USDJPY appreciates in Asian hours (call up, 20:00-24:00 NY)", "control", 0.50, 240),
    _r("B_round_number", "F10-B", "First round-number touch in a window: call the bounce", "control", 0.50, 29),
    _r("D_donchian", "F10-D", "Donchian trend state at window start: call continuation", "control", 0.50, 120),
    _r("M1_zone_return", "F11-M1", "Supply/demand zone first return (M15)", "unstable", 0.50, 60, True),
    _r("M2_consolidation_fade", "F11-M2", "Consolidation range-edge fade (M15)", "control", 0.50, 60, True),
    _r("M3_follow_through", "F11-M3", "Trend follow-through after a small pullback (M15)", "control", 0.50, 60, True),
    _r("M4_orb_retest", "F11-M4", "Opening-range break and retest (M15)", "control", 0.50, 60, True),
    _r("M5_level_retest", "F11-M5", "Key-level break and retest (M15)", "control", 0.50, 60, True),
    _r("M6_compression_breakout", "F11-M6", "Compression breakout (M15)", "control", 0.50, 60, True),
    _r("F9_D1_away", "F9", "Asian window: move away from the nearest prior-day high/low", "control", 0.50, 240),
    _r("F9_H4_away", "F9", "Asian window: move away from the nearest H4 swing level", "control", 0.50, 240),
    _r("F8_trend_pullback_1R", "F8", "Scaled H4/H1/M15 trend-pullback: +1R before -1R", "control", 0.50, 480, True),
    _r("generic_reversal", "F17", "Reversal after a >=1.5x typical 30-min move, any NY hour (30m hold)", "control", 0.50, 30),   # appended LAST so existing T-ids do not shift
    _r("away_pdhl_2100", "F19-S2", "21:00 NY: move away from the nearest prior-day high/low (2h window, net move >=5 pips)", "control", 0.50, 120),   # added 1 Jan 2027, appended LAST so existing T-ids do not shift
]}
# control hypotheses (retired ids cannot predict; control tracking gets its own ids). Tested n and results are from the research ledger.
CONTROL_HYP = {rid: f"T-{i+1:03d}" for i, rid in enumerate(r for r in LIB if LIB[r].tier in ("control", "unstable"))}
for rid, hid in CONTROL_HYP.items(): LIB[rid] = RuleDef(**{**LIB[rid].__dict__, "hyp_id": hid, "hyp_version": 1})

# ------------------------------------------------------------------ helpers
def _horizon(score, entry_idx):
    k = score["kind"]
    return {"open_gap": lambda: score["h"], "net_window": lambda: score["len"], "touch_R": lambda: score["hold"], "level_close": lambda: max(1, score["end"] - entry_idx + 1)}[k]()

def sig(rule, pair, decision_utc, direction, entry_idx, ref, score, **extra):
    return dict(rule=rule, pair=pair, decision_utc=decision_utc, direction=direction, index=int(entry_idx), ref=float(ref), horizon=int(_horizon(score, int(entry_idx))), score=score, **extra)

def _now_idx(bars, as_of): return int(as_of.timestamp() // 60) - bars.t0

def tail(bars, as_of, days=TAIL_DAYS):
    """Complete minutes only: the minute containing as_of is not included. Returns (Bars, offset)."""
    hi = max(0, min(bars.n, _now_idx(bars, as_of))); lo = max(0, hi - days * 1440)
    return Bars(bars.pair, bars.t0 + lo, {k: v[lo:hi] for k, v in bars.a.items()}), lo

def _complete_mask(df, freq, t0, hi):
    """True where the bar's nominal period has ended by the end of the last complete minute (hi = exclusive count of complete minutes)."""
    if freq in ("4h", "1D"): start = pd.DatetimeIndex(df.key) + pd.Timedelta(hours=17)
    else: start = pd.DatetimeIndex(df.key)
    end_wall = start + pd.Timedelta(freq if freq != "1D" else "1D")
    end_utc = end_wall.tz_localize("America/New_York", ambiguous=False, nonexistent="shift_forward").tz_convert("UTC")
    end_idx = ((end_utc - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(minutes=1)).to_numpy() - t0   # unit-agnostic (pandas 3 uses microseconds)
    return end_idx <= hi

def frames(tb, freqs):
    """bars_tf plus a 'complete' flag per bar."""
    hi = tb.n; B = tp.bars_tf(tb.a, tb.t0, freqs)
    for f in freqs: B[f]["complete"] = _complete_mask(B[f], f, tb.t0, hi)
    return B

def _done(df): return df[df.complete].reset_index(drop=True)

def _mids(tb, pip):
    a = tb.a; f = lambda k: (a["bid_" + k] + a["ask_" + k]) / 2 / pip
    return f("o"), f("h"), f("l"), f("c")

def _days(as_of, days_back):
    d = as_of.astimezone(timezone.utc).date()
    return [d - timedelta(days=k) for k in range(days_back + 2, -1, -1)]

# ------------------------------------------------------------------ simple clock rules
def detect_fix_family(bars, as_of, days_back):
    out = []; v = BarsView(bars, as_of); 
    for d in _days(as_of, days_back):
        if decision_time_fix(d) <= as_of:
            s = fix_reversal_signal(v, d)
            if s: out.append(sig("fix_reversal", bars.pair, s["decision_utc"], s["direction"], s["index"], s["ref"], dict(kind="open_gap", start=s["index"], h=30, min_abs=1.0), pre_move_pips=s["pre_move_pips"]))
            u = decision_time_fix(d)
            if u.weekday() < 5 and _is_open_ny(u):
                i = bars.index_of(u)
                if i >= 60:
                    try: x1, x0 = v.open(i), v.open(i - 15)
                    except Exception: continue
                    if not (np.isnan(x1) or np.isnan(x0)) and abs(x1 - x0) >= 3.0:
                        out.append(sig("fix15", bars.pair, u, "down" if x1 - x0 > 0 else "up", i, x1, dict(kind="open_gap", start=i, h=15, min_abs=1.0), pre_move_pips=float(x1 - x0)))
        if decision_time_1500(d) <= as_of:
            s = reversal_1500_signal(v, d)
            if s: out.append(sig("reversal_1500", bars.pair, s["decision_utc"], s["direction"], s["index"], s["ref"], dict(kind="open_gap", start=s["index"], h=30, min_abs=1e-9), pre_move_pips=s["pre_move_pips"]))
    return out

def detect_generic_reversal(bars, as_of, days_back):
    """Family 17 rule at every NY hour mark: move over prior 30 min >= 1.5x mean |same move| at this hour over the prior 40 weekdays (>=20 valid); call the reversal. Same logic as scripts/run_family17.py."""
    out = []; v = BarsView(bars, as_of); NYZ = ZoneInfo("America/New_York")
    for d in _days(as_of, days_back):
        for h in range(24):
            u = datetime(d.year, d.month, d.day, h, 0, tzinfo=NYZ).astimezone(timezone.utc)
            if u.astimezone(NYZ).hour != h: continue
            if u > as_of or d.weekday() >= 5 or not _is_open_ny(u): continue
            i = bars.index_of(u)
            if i < 3000: continue
            try: x1, x0 = v.open(i), v.open(i - 30)
            except Exception: continue
            if np.isnan(x1) or np.isnan(x0): continue
            mv = x1 - x0; hist = []; dd = d
            while len(hist) < 40 and (d - dd).days < 120:
                dd -= timedelta(days=1)
                if dd.weekday() >= 5: continue
                uu = datetime(dd.year, dd.month, dd.day, h, 0, tzinfo=NYZ).astimezone(timezone.utc); j = bars.index_of(uu)
                if j >= 30 and j < len(v._o) and not np.isnan(v._o[j]) and not np.isnan(v._o[j - 30]): hist.append(abs(v._o[j] - v._o[j - 30]))
            if len(hist) < 20 or abs(mv) < 1.5 * float(np.mean(hist)) or mv == 0: continue
            out.append(sig("generic_reversal", bars.pair, u, "down" if mv > 0 else "up", i, x1, dict(kind="open_gap", start=i, h=30, min_abs=1e-9), pre_move_pips=float(mv)))
    return out

def detect_windows(bars, as_of, days_back, tb, lo):
    """A1, A2, D, F9 (window-start rules) and B (first round-number touch)."""
    out = []; pair = bars.pair; pip = PIP[pair]; v = BarsView(bars, as_of); o, h, l, c = _mids(tb, pip)
    B = frames(tb, ("1h", "1D", "4h")); H1 = _done(B["1h"]); D1 = _done(B["1D"]); H4 = _done(B["4h"])
    h1h, h1l, h1c, h1e = H1.h.values / pip, H1.l.values / pip, H1.c.values / pip, H1.e.values
    sh, sl = tp.fractals(H4.h.values, H4.l.values)
    for d in _days(as_of, days_back):
        for wn, (hhmm, L) in W10.items():
            u = local_to_utc_minute(d, hhmm)
            if u is None or not _is_open_ny(u) or u > as_of: continue
            i = bars.index_of(u)
            if i < 3000: continue
            try: p0 = v.open(i)
            except Exception: continue
            if np.isnan(p0): continue
            ns = dict(kind="net_window", start=i, len=L, min_abs=5.0)
            if wn == "LONDON_02-05" and bars.pair in ("EURUSD", "GBPUSD"): out.append(sig("A1_london_home_hours", pair, u, "down", i, p0, ns))
            if wn == "ASIA_20-24" and bars.pair == "USDJPY": out.append(sig("A2_asia_home_hours", pair, u, "up", i, p0, ns))
            il = i - lo                                           # local index of the window start in the tail arrays
            j = int(np.searchsorted(h1e, il, side="left")) - 1
            if j >= 30:
                dd = M10.donchian_dir(h1h, h1l, h1c, j)
                if dd != 0: out.append(sig("D_donchian", pair, u, "up" if dd > 0 else "down", i, p0, ns))
            if wn == "ASIA_20-24":
                jd = int(np.searchsorted(D1.e.values, il, side="left")) - 1; levs = {}
                if jd >= 1: levs["F9_D1_away"] = (D1.h.values[jd] / pip, D1.l.values[jd] / pip)
                k = int(np.searchsorted(H4.e.values, il, side="left")) - 1; ih = np.flatnonzero(sh[:k]); iL = np.flatnonzero(sl[:k])
                if k >= 30 and len(ih) and len(iL): levs["F9_H4_away"] = (H4.h.values[ih[-1]] / pip, H4.l.values[iL[-1]] / pip)
                for nm, (Hh, Ll) in levs.items():
                    up = Hh - p0 if Hh > p0 else np.inf; dn = p0 - Ll if Ll < p0 else np.inf
                    if np.isfinite(up) and np.isfinite(dn): out.append(sig(nm, pair, u, "down" if up < dn else "up", i, p0, dict(kind="net_window", start=i, len=240, min_abs=5.0)))
            # B: first round-number touch (50-pip spacing) inside the window, using complete minutes only
            t = M10.first_round_touch(h, l, c, il, L, 50.0)
            if t is not None:
                m, lvl, ap = t; mg = m + lo; du = datetime.fromtimestamp((bars.t0 + mg + 1) * 60, tz=timezone.utc)
                if du <= as_of: out.append(sig("B_round_number", pair, du, "down" if -ap < 0 else "up", mg + 1, lvl, dict(kind="level_close", level=float(lvl), end=int(mg + 30), min_abs=2.0)))
    return out

# ------------------------------------------------------------------ M15 models (F11) and F8
def m6_live(o, h, l, c, win_ok, n=8, look=480, ratio=0.6):
    """Same logic as models11.m6_compression_breakout, minus its end-of-data bound (the research loop stops 9 bars before the last bar, which live would delay signals by ~2 hours)."""
    out = []; N = len(c); rngs = np.full(N, np.nan)
    for k in range(n - 1, N): rngs[k] = h[k - n + 1:k + 1].max() - l[k - n + 1:k + 1].min()
    last = -10**9
    for k in range(look + n, N - 1):
        if k - last < n: continue
        base = np.nanmean(rngs[k - look:k - n:4])
        if not np.isfinite(base) or rngs[k] >= ratio * base: continue
        hi = h[k - n + 1:k + 1].max(); lo = l[k - n + 1:k + 1].min()
        for q in range(k + 1, min(k + 9, N)):
            if c[q] > hi or c[q] < lo:
                if win_ok[q]: out.append((q, 1 if c[q] > hi else -1))
                last = k; break
    return out

def _cal_ok(EV, ep_min): return len(EV) > 0 and EV.max() >= ep_min

def detect_m15(bars, as_of, days_back, tb, lo, EV):
    out = []; pair = bars.pair; pip = PIP[pair]
    B = frames(tb, ("15min", "1D", "4h")); q = B["15min"]; D1 = _done(B["1D"]); H4 = _done(B["4h"])
    if len(q) < 200: return out
    o, h, l, c = (q[x].values / pip for x in "ohlc"); s = q.s.values; atr = tp.atr(h, l, c, 14); n_c = int(q.complete.sum()) if q.complete.all() else int(np.flatnonzero(~q.complete.values)[0])
    nxt = np.r_[s[1:], s[-1]]; ep = tb.t0 + nxt
    ny = pd.to_datetime(ep * 60, unit="s", utc=True).tz_convert("America/New_York"); hr = ny.hour.values; wd = ny.weekday.values
    in_win = (hr >= 20) | ((hr >= 2) & (hr < 5)) | ((hr >= 7) & (hr < 9)) | ((hr >= 10) & (hr < 12))
    j = np.searchsorted(EV, ep); near = np.zeros(len(ep), bool)
    for dj in (-1, 0):
        jj = np.clip(j + dj, 0, len(EV) - 1); near |= np.abs(EV[jj] - ep) <= 30
    cal = ep <= EV.max() if len(EV) else np.zeros(len(ep), bool)
    contiguous = (np.r_[s[1:], s[-1] + 99] - q.e.values) <= 15
    win_ok = in_win & (wd < 5) & ~near & contiguous & cal
    starts = {w: [] for w in W11}; lv = {w: ([], []) for w in W11}; lv4 = {w: ([], []) for w in W11}
    sh, sl = tp.fractals(H4.h.values, H4.l.values)
    for d in _days(as_of, TAIL_DAYS):
        for w, (hhmm, nb) in W11.items():
            u = local_to_utc_minute(d, hhmm)
            if u is None or not _is_open_ny(u): continue
            i = tb.index_of(u)
            if i < 3000: continue
            starts[w].append(int(np.searchsorted(s, i)))
            jd = int(np.searchsorted(D1.e.values, i, side="left")) - 1
            lv[w][0].append(D1.h.values[jd] / pip if jd >= 1 else np.nan); lv[w][1].append(D1.l.values[jd] / pip if jd >= 1 else np.nan)
            jh = int(np.searchsorted(H4.e.values, i, side="left")) - 1; ih = np.flatnonzero(sh[:max(jh, 0)]); iL = np.flatnonzero(sl[:max(jh, 0)])
            lv4[w][0].append(H4.h.values[ih[-1]] / pip if len(ih) else np.nan); lv4[w][1].append(H4.l.values[iL[-1]] / pip if len(iL) else np.nan)
    ev = {"M1_zone_return": M11.m1_zone_return(o, h, l, c, atr, win_ok), "M2_consolidation_fade": M11.m2_consolidation_fade(o, h, l, c, win_ok),
          "M3_follow_through": M11.m3_follow_through(o, h, l, c, win_ok), "M6_compression_breakout": m6_live(o, h, l, c, win_ok), "M4_orb_retest": [], "M5_level_retest": []}
    for w, (hhmm, nb) in W11.items():
        ev["M4_orb_retest"] += M11.m4_orb_retest(o, h, l, c, starts[w], nb, win_ok)
        ev["M5_level_retest"] += M11.m5_level_retest(o, h, l, c, np.array(lv[w][0]), np.array(lv[w][1]), starts[w], nb, win_ok)
        ev["M5_level_retest"] += M11.m5_level_retest(o, h, l, c, np.array(lv4[w][0]), np.array(lv4[w][1]), starts[w], nb, win_ok)
    lim = as_of - timedelta(days=days_back + 1)
    for rid, lst in ev.items():
        for k, pred in set(lst):
            if k + 1 >= len(s) or not win_ok[k] or k >= n_c: continue
            e = int(s[k + 1]) + lo; du = datetime.fromtimestamp((bars.t0 + e) * 60, tz=timezone.utc)
            if du > as_of or du < lim: continue
            out.append(sig(rid, pair, du, "up" if pred > 0 else "down", e, np.nan, dict(kind="net_window", start=e, len=60, min_abs=3.0), model_k=int(k)))
    # F8: scaled trend-pullback; H4 bias role = 4h bars, leg role = 1h bars, trigger role = M15 (with the forming bar kept so the next bar start exists)
    B8 = frames(tb, ("4h", "1h", "15min")); d4, d1h = _done(B8["4h"]), _done(B8["1h"]); m15 = B8["15min"]
    if len(d4) > 120 and len(d1h) > 200:
        for cnd in tp.find_candidates(d4, d1h, m15, P8):
            e = int(cnd["entry_idx"]); ge = e + lo; du = datetime.fromtimestamp((bars.t0 + ge) * 60, tz=timezone.utc)
            if du > as_of or du < lim or not _cal_ok(EV, tb.t0 + e) or not tp.session_ok(tb.t0 + e, EV, P8): continue
            if e >= tb.n or np.isnan(tb.a["bid_o"][e]): continue
            entry = (tb.a["bid_o"][e] + tb.a["ask_o"][e]) / 2; stop = cnd["ext"] - cnd["dir"] * P8["stop_buf"] * cnd["atr"]; rd = abs(entry - stop)
            if rd <= 0 or (cnd["dir"] == 1 and stop >= entry) or (cnd["dir"] == -1 and stop <= entry) or rd > P8["max_stop_atr"] * cnd["atr"]: continue
            out.append(sig("F8_trend_pullback_1R", pair, du, "up" if cnd["dir"] == 1 else "down", ge, entry / pip, dict(kind="touch_R", start=ge, stop_pips=float(rd / pip), k=1, hold=480)))
    return out

def detect_away_pdhl_2100(bars, as_of, days_back):
    """Family 19, strategy S2 at the 21:00 NY start (frozen definition, scripts/run_family19.py): weekdays, market open. Prior day = the completed 17:00-17:00 NY day (mid high/low).
    Call = move away from the nearer of that day's high and low, if the 21:00 mid open is strictly between them. Scored over 120 min, mid open to mid close, net move >= 5 pips (else no scored move)."""
    out = []; NYZ = ZoneInfo("America/New_York"); a = bars.a; pip = PIP[bars.pair]
    for d in _days(as_of, days_back):
        u = datetime(d.year, d.month, d.day, 21, 0, tzinfo=NYZ).astimezone(timezone.utc)
        if u > as_of or d.weekday() >= 5 or not _is_open_ny(u) or u.astimezone(NYZ).hour != 21: continue
        i = bars.index_of(u)
        if i < 3000: continue
        t17 = datetime(d.year, d.month, d.day, 17, 0, tzinfo=NYZ); e = bars.index_of(t17.astimezone(timezone.utc)); s0 = bars.index_of((t17 - timedelta(days=1)).astimezone(timezone.utc))
        if e < 0 or s0 < 0 or e > i: continue
        hi = (a["bid_h"][s0:e] + a["ask_h"][s0:e]) / 2; lo = (a["bid_l"][s0:e] + a["ask_l"][s0:e]) / 2
        if np.isnan(hi).all() or np.isnan(lo).all() or np.isnan(a["bid_o"][i]) or np.isnan(a["ask_o"][i]): continue
        H, L_ = float(np.nanmax(hi)), float(np.nanmin(lo)); p0 = float((a["bid_o"][i] + a["ask_o"][i]) / 2)
        up = (H - p0) / pip if H > p0 else np.inf; dn = (p0 - L_) / pip if L_ < p0 else np.inf
        if not (np.isfinite(up) and np.isfinite(dn)): continue
        out.append(sig("away_pdhl_2100", bars.pair, u, "down" if up < dn else "up", i, p0 / pip, dict(kind="net_window", start=i, len=120, min_abs=5.0), dist_to_high_pips=float(up), dist_to_low_pips=float(dn)))
    return out

def detect_all(bars: dict, as_of: datetime, EV, days_back=3, only=None):
    """All signals whose decision time is within the last `days_back` days and not after as_of."""
    res = []
    for pair, b in bars.items():
        tb, lo = tail(b, as_of)
        res += detect_fix_family(b, as_of, days_back)
        res += detect_generic_reversal(b, as_of, days_back)
        res += detect_away_pdhl_2100(b, as_of, days_back)
        res += detect_windows(b, as_of, days_back, tb, lo)
        res += detect_m15(b, as_of, days_back, tb, lo, EV)
    return [s for s in res if only is None or s["rule"] in only]

# ------------------------------------------------------------------ scoring
def score_signal(bars, s, as_of):
    """Evaluate a stored signal's scoring spec with bars known at as_of. Returns None if not ready, else dict(hit, fw_pips, gross_pips, net_pips, flat)."""
    v = BarsView(bars, as_of); sc = s["score"]; pip = PIP[bars.pair]; call = 1 if s["direction"] == "up" else -1; a = bars.a; k = sc["kind"]; now = _now_idx(bars, as_of)
    bo, ao, bc, ac = a["bid_o"] / pip, a["ask_o"] / pip, a["bid_c"] / pip, a["ask_c"] / pip
    if k == "open_gap":
        i, ex = sc["start"], sc["start"] + sc["h"]
        if now < ex + 1: return None
        ref, end = (bo[i] + ao[i]) / 2, (bo[ex] + ao[ex]) / 2; e_in = (ao[i] if call > 0 else bo[i]); e_out = (bo[ex] if call > 0 else ao[ex]); net = call * (e_out - e_in)
    elif k == "net_window":
        i, L = sc["start"], sc["len"]; ex = i + L - 1
        if now < i + L: return None
        ref, end = (bo[i] + ao[i]) / 2, (bc[ex] + ac[ex]) / 2; e_in = (ao[i] if call > 0 else bo[i]); e_out = (bc[ex] if call > 0 else ac[ex]); net = call * (e_out - e_in)
    elif k == "level_close":
        ex = sc["end"]
        if now < ex + 1: return None
        ref, end = sc["level"], (bc[ex] + ac[ex]) / 2; i = s["index"]; e_in = (ao[i] if call > 0 else bo[i]); e_out = (bc[ex] if call > 0 else ac[ex]); net = call * (e_out - e_in)
    elif k == "touch_R":
        i, H = sc["start"], sc["hold"]
        if now < i + H: return None
        hi = (a["bid_h"][i:i + H] + a["ask_h"][i:i + H]) / 2 / pip; lo_ = (a["bid_l"][i:i + H] + a["ask_l"][i:i + H]) / 2 / pip; entry = (bo[i] + ao[i]) / 2; rd = sc["stop_pips"]
        tgt, stp = (hi >= entry + sc["k"] * rd, lo_ <= entry - rd) if call > 0 else (lo_ <= entry - sc["k"] * rd, hi >= entry + rd)
        ft = np.flatnonzero(tgt); fs = np.flatnonzero(stp); ft = ft[0] if len(ft) else 10**9; fs = fs[0] if len(fs) else 10**9
        if ft == 10**9 and fs == 10**9: return dict(hit=None, fw_pips=0.0, gross_pips=0.0, net_pips=None, flat=True)
        win = ft < fs; g = sc["k"] * rd if win else -rd
        return dict(hit=int(win), fw_pips=float(g), gross_pips=float(g), net_pips=None, flat=False)
    else: raise ValueError(k)
    fw = end - ref
    if np.isnan(fw): return dict(hit=None, fw_pips=None, gross_pips=None, net_pips=None, flat=True)
    if abs(fw) < sc.get("min_abs", 0.0) or fw == 0: return dict(hit=None, fw_pips=float(fw), gross_pips=float(call * fw), net_pips=None if np.isnan(net) else float(net), flat=True)
    return dict(hit=int(np.sign(fw) == call), fw_pips=float(fw), gross_pips=float(call * fw), net_pips=None if np.isnan(net) else float(net), flat=False)
