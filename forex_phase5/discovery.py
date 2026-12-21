"""Discovery lane: scans for conditional direction patterns and turns them into LEADS for a human. It cannot approve anything, change the live rules or touch the prediction ledger.
Rules of the lane (enforced in code):
 - a fixed probe catalogue (versioned); every scan logs how many probes it ran, so the multiple-testing burden only ever grows
 - a lead needs: n >= 100, Benjamini-Hochberg q < 0.05 inside the scan, the same direction in both halves of the data, and (for 'strong') p x cumulative burden < 0.05
 - leads go to the Phase 4 idea queue as proposed_by='analysis' and stay there until a human approves; an approved lead still needs a written rule, a pre-registration and a forward test
 - 'history' scans are exploration only (data earlier tests already used); 'forward' scans use only data after the freeze date"""
from __future__ import annotations
import json, os, hashlib, math, numpy as np, pandas as pd
from datetime import datetime, timedelta, timezone, date
from forex_study.sim import PIP, local_to_utc_minute
from forex_study.panel import _is_open_ny
from forex_phase3.multitest import bh_qvalues
CATALOGUE_VERSION = "1.0"; BASE_BURDEN = 70      # distinct ideas and variants tested before this lane existed (research ledger)
FREEZE_DATE = date(2026, 12, 12)
WINDOWS = {"ASIA_20-24": ("20:00", 240), "LONDON_02-05": ("02:00", 180), "NY_07-09": ("07:00", 120), "LCLOSE_10-12": ("10:00", 120)}
MIN_MOVE = 5.0; MIN_N = 100
FEATURES = ["pre3h_sign", "pre3h_size", "pre30_sign", "day_color", "close_loc", "trend5", "trend20", "weekday", "vol_tercile", "other1_pre3h", "other2_pre3h", "month_edge"]

def _sgn(x): return "up" if x > 0 else "down"

def window_table(bars: dict, d0: date, d1: date):
    """One row per (pair, day, window): outcome = net move of the window in pips (scored if >=5), plus features that are all known before the window opens."""
    rows = []; P = list(bars)
    mo = {p: (bars[p].a["bid_o"] + bars[p].a["ask_o"]) / 2 / PIP[p] for p in P}; mc = {p: (bars[p].a["bid_c"] + bars[p].a["ask_c"]) / 2 / PIP[p] for p in P}
    for p in P:
        b = bars[p]; others = [q for q in P if q != p]
        d = d0; hist = []; days = []
        while d <= d1:
            if d.weekday() < 5:
                for wn, (hhmm, L) in WINDOWS.items():
                    u = local_to_utc_minute(d, hhmm)
                    if u is None or not _is_open_ny(u): continue
                    i = b.index_of(u)
                    if i < 1500 * 4 or i + L >= b.n or np.isnan(mo[p][i]) or np.isnan(mc[p][i + L - 1]) or np.isnan(mo[p][i - 180]) or np.isnan(mo[p][i - 30]): continue
                    net = mc[p][i + L - 1] - mo[p][i]; pre3 = mo[p][i] - mo[p][i - 180]; pre30 = mo[p][i] - mo[p][i - 30]
                    # previous completed 17:00-17:00 day and trailing daily closes (by minute offsets, no look-ahead)
                    j17 = i - ((u.astimezone(__import__("zoneinfo").ZoneInfo("America/New_York")).hour - 17) % 24) * 60 - u.minute          # last 17:00 NY at or before the window start
                    d1_, d1c, d5c, d20c = j17 - 1440, mc[p][j17 - 1], mc[p][j17 - 1 - 5 * 1440] if j17 - 1 - 5 * 1440 > 0 else np.nan, mc[p][j17 - 1 - 20 * 1440] if j17 - 1 - 20 * 1440 > 0 else np.nan
                    seg_h = np.nanmax((bars[p].a["bid_h"][d1_:j17] + bars[p].a["ask_h"][d1_:j17]) / 2 / PIP[p]); seg_l = np.nanmin((bars[p].a["bid_l"][d1_:j17] + bars[p].a["ask_l"][d1_:j17]) / 2 / PIP[p]); d1o = mo[p][d1_]
                    loc = (d1c - seg_l) / (seg_h - seg_l) if seg_h > seg_l else np.nan; rng24 = seg_h - seg_l
                    hist.append(rng24); scale = np.nanmedian(hist[-60:]) if len(hist) >= 20 else np.nan
                    f = dict(pair=p, day=d, win=wn, net=net, scored=abs(net) >= MIN_MOVE, pre3h_sign=_sgn(pre3), pre3h_size="large" if abs(pre3) > 1.5 * np.nanmedian(np.abs([pre3] + [0])) and abs(pre3) > 6 else "small",
                             pre30_sign=_sgn(pre30), day_color=_sgn(d1c - d1o), close_loc="high" if loc >= 0.7 else "low" if loc <= 0.3 else "mid",
                             trend5=_sgn(d1c - d5c) if np.isfinite(d5c) else None, trend20=_sgn(d1c - d20c) if np.isfinite(d20c) else None, weekday=d.strftime("%a"),
                             vol_tercile=None if not np.isfinite(scale) else ("high" if rng24 > 1.2 * scale else "low" if rng24 < 0.8 * scale else "mid"), month_edge="end" if (d + timedelta(days=3)).month != d.month else "start" if d.day <= 3 else "mid")
                    for k, q in enumerate(others[:2]):
                        bq = bars[q]; iq = bq.index_of(u); x = mo[q][iq] - mo[q][iq - 180] if iq >= 180 and not np.isnan(mo[q][iq]) and not np.isnan(mo[q][iq - 180]) else np.nan
                        f[f"other{k+1}_pre3h"] = None if not np.isfinite(x) else _sgn(x)
                    rows.append(f)
            d += timedelta(days=1)
    return pd.DataFrame(rows)

def _two_sided_p(k, n):
    if n == 0: return 1.0
    z = (k - n / 2) / math.sqrt(n / 4); return float(math.erfc(abs(z) / math.sqrt(2)))

def scan(table: pd.DataFrame, burden_before: int):
    """Test every (window, pair, feature, value) cell: is 'up' more or less frequent than 50% among scored windows? Returns (all probes, leads)."""
    T = table[table.scored].copy(); T["up"] = (T.net > 0).astype(int); mid = T.day.sort_values().iloc[len(T) // 2] if len(T) else None; out = []
    for (win, pair), g in T.groupby(["win", "pair"]):
        for ft in FEATURES:
            for val, h in g.groupby(ft):
                n = len(h); k = int(h.up.sum())
                if n < 20: continue
                a = h[h.day < mid]; b = h[h.day >= mid]; ra = a.up.mean() if len(a) else np.nan; rb = b.up.mean() if len(b) else np.nan
                out.append(dict(win=win, pair=pair, feature=ft, value=val, n=n, up_rate=k / n, p=_two_sided_p(k, n), call="up" if k / n > 0.5 else "down", same_dir_halves=bool(len(a) >= 10 and len(b) >= 10 and (ra - .5) * (rb - .5) > 0 and (ra - .5) * (k / n - .5) > 0)))
    P = pd.DataFrame(out)
    if P.empty: return P, P
    P["q"] = bh_qvalues(P.p.values); total = burden_before + len(P); P["p_burden"] = np.minimum(1.0, P.p * total)
    P["lead"] = (P.n >= MIN_N) & (P.q < 0.05) & P.same_dir_halves; P["strong"] = P.lead & (P.p_burden < 0.05)
    return P, P[P.lead].sort_values("p")

class SearchLog:
    """Append-only hash-chained record of every scan, so the multiple-testing burden cannot be quietly reset."""
    def __init__(self, path): self.path = path
    def rows(self): return [json.loads(x) for x in open(self.path).read().splitlines() if x.strip()] if os.path.exists(self.path) else []
    def burden(self): return BASE_BURDEN + sum(r["probes"] for r in self.rows())
    def head(self): r = self.rows(); return r[-1]["chain"] if r else "GENESIS"
    def append(self, rec):
        prev = self.head(); body = json.dumps(rec, sort_keys=True); rec = dict(rec, prev=prev, chain=hashlib.sha256((prev + body).encode()).hexdigest())
        with open(self.path, "a") as f: f.write(json.dumps(rec, sort_keys=True) + "\n")
    def verify(self):
        prev = "GENESIS"; probs = []
        for k, r in enumerate(self.rows()):
            core = {a: b for a, b in r.items() if a not in ("prev", "chain")}
            if r["prev"] != prev or r["chain"] != hashlib.sha256((prev + json.dumps(core, sort_keys=True)).encode()).hexdigest(): probs.append(f"search log row {k}: chain broken")
            prev = r["chain"]
        return probs

def run_scan(bars, d0, d1, mode, log: SearchLog, now: datetime):
    """mode 'forward' needs d0 >= FREEZE_DATE; mode 'history' is exploration only. Logs the probe count. Returns (probes, leads)."""
    if mode not in ("forward", "history"): raise ValueError(mode)
    if mode == "forward" and d0 < FREEZE_DATE: raise ValueError("a forward scan may only use data from the freeze date onward")
    T = window_table(bars, d0, d1); P, leads = scan(T, log.burden())
    log.append(dict(at_utc=now.isoformat(), mode=mode, from_=str(d0), to=str(d1), catalogue=CATALOGUE_VERSION, probes=int(len(P)), leads=int(len(leads)), strong=int(P.strong.sum()) if len(P) else 0, scored_windows=int(T.scored.sum()) if len(T) else 0))
    return P, leads

def submit_leads(store4, leads: pd.DataFrame, mode: str, d0, d1, registry_statements=()):
    """Queue leads for a human. proposed_by is always 'analysis'; nothing here can approve."""
    ids = []
    for _, r in leads.iterrows():
        iid = "D-" + hashlib.sha1(f"{mode}|{r.win}|{r.pair}|{r.feature}|{r.value}".encode()).hexdigest()[:8]
        if store4.queue_state(iid): continue
        st = f"{r.pair} {r.win}: when {r.feature} = {r.value}, the window closes {r.call} more often than not"
        store4.submit_idea(iid, st, f"Automated {mode} scan {d0}..{d1}: {r.n} windows, up-rate {r.up_rate:.1%}, BH q={r.q:.3f}, same direction in both halves, burden-adjusted p={r.p_burden:.3f}. A LEAD only: needs a written rule, pre-registration and a forward test.",
                           "analysis", dict(metric="forward hit rate of the called direction", amount=0.52, comparison=">"), registry_statements); ids.append(iid)
    return ids
