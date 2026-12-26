"""Family 16 - out-of-time replication of the fix reversal (R1) and 15:00 reversal (R2) on 2003-2019. One shot, locked.
--validate GLOB: mechanics check on already-seen data (no lock, no marker, nothing written to results)."""
import sys, glob, json, hashlib, os, warnings, argparse, numpy as np, pandas as pd
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
ap = argparse.ArgumentParser(); ap.add_argument("--validate", default=None); ap.add_argument("--from-year", type=int, default=2003); ap.add_argument("--to-year", type=int, default=2019); a = ap.parse_args()
if not a.validate:
    lp = f"{ROOT}/preregistration/family16_v1.0_LOCKED.json"; raw = open(lp).read(); pre = json.loads(raw)
    assert hashlib.sha256(raw.encode()).hexdigest() == open(lp.replace(".json", ".sha256")).read().split()[0], "LOCK MISMATCH"
    for k, v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}", "rb").read()).hexdigest() == v, f"CODE CHANGED {k}"
    mk = f"{ROOT}/preregistration/RUN_STARTED_family16.txt"; assert not os.path.exists(mk), "already run"; open(mk, "w").write("started\n"); print("lock verified", flush=True)
from forex_phase5.feed import BarsView, load_live
from forex_phase5.signals import fix_reversal_signal, reversal_1500_signal, decision_time_fix, decision_time_1500
from forex_study.panel import _is_open_ny
NY = ZoneInfo("America/New_York"); PAIRS = ("EURUSD", "GBPUSD", "USDJPY"); rng = np.random.default_rng(20261226); ALPHA = 0.05 / 2
def boot_p(hit, days, B=10000):
    ud, inv = np.unique(days, return_inverse=True); s = np.bincount(inv, hit - 0.5); c = np.bincount(inv); idx = rng.integers(0, len(ud), (B, len(ud))); m = s[idx].sum(1) / c[idx].sum(1); return float((m <= 0).mean())
def events(bars, d0, d1, V=None, shift_fix_min=0, shift_1500_min=0):
    """All R1/R2 events (and placebo events at shifted clock times) for one pair. as_of = decision + 31 min so the outcome is knowable; signals read only data up to the decision minute."""
    out = []; d = d0
    while d <= d1:
        if d.weekday() < 5:
            for rule, fn, dt0, sh, minabs in (("R1", fix_reversal_signal, decision_time_fix, shift_fix_min, 1.0), ("R2", reversal_1500_signal, decision_time_1500, shift_1500_min, 1e-9)):
                if sh: continue
                u = dt0(d); v = V; s = fn(v, d)
                if not s: continue
                i = s["index"]; fw = v.open(i + 30) - v.open(i)
                if np.isnan(fw) or abs(fw) < minabs or fw == 0: continue
                out.append(dict(rule=rule, pair=bars.pair, day=d, year=d.year, call=1 if s["direction"] == "up" else -1, fw=float(fw), hit=int(np.sign(fw) == (1 if s["direction"] == "up" else -1)), gross=float((1 if s["direction"] == "up" else -1) * fw)))
        d += timedelta(days=1)
    return out
def placebo_events(bars, d0, d1, tag, hour_local, tz, minabs, thr_fixed=None, scale_mult=None, V=None):
    """Same 30m/30m reversal logic at another clock time. R1-style: fixed 3-pip threshold. R2-style: 1.5x trailing 40-weekday mean."""
    from forex_phase5.signals import NY as NYZ
    out = []; v_all = None; d = d0; z = ZoneInfo(tz)
    while d <= d1:
        if d.weekday() < 5:
            u = datetime(d.year, d.month, d.day, hour_local, 0, tzinfo=z).astimezone(timezone.utc)
            if _is_open_ny(u):
                v = V; i = bars.index_of(u)
                if i >= 3000:
                    try: x1, x0, x2 = v.open(i), v.open(i - 30), v.open(i + 30)
                    except Exception: x1 = x0 = x2 = np.nan
                    if not (np.isnan(x1) or np.isnan(x0) or np.isnan(x2)):
                        mv = x1 - x0; fire = False
                        if thr_fixed is not None: fire = abs(mv) >= thr_fixed
                        else:
                            hist = []; dd = d
                            while len(hist) < 40 and (d - dd).days < 120:
                                dd -= timedelta(days=1)
                                if dd.weekday() >= 5: continue
                                uu = datetime(dd.year, dd.month, dd.day, hour_local, 0, tzinfo=z).astimezone(timezone.utc); j = bars.index_of(uu)
                                if j >= 30 and not np.isnan(v._o[j]) and not np.isnan(v._o[j - 30]): hist.append(abs(v._o[j] - v._o[j - 30]))
                            fire = len(hist) >= 20 and abs(mv) >= scale_mult * float(np.mean(hist))
                        fw = x2 - x1
                        if fire and abs(fw) >= minabs and fw != 0:
                            call = -1 if mv > 0 else 1; out.append(dict(rule=tag, pair=bars.pair, day=d, year=d.year, hit=int(np.sign(fw) == call), gross=float(call * fw)))
        d += timedelta(days=1)
    return out
def summarize(df, label):
    n = len(df)
    if n == 0: return dict(label=label, n=0)
    r = dict(label=label, n=n, hit_rate=float(df.hit.mean()), mean_gross_pips=float(df.gross.mean()), p_one_sided=boot_p(df.hit.values.astype(float), df.day.astype(str).values) if n >= 30 else None)
    r["by_pair"] = {p: (int(len(g)), round(float(g.hit.mean()), 4)) for p, g in df.groupby("pair")}
    r["by_year"] = {int(y): (int(len(g)), round(float(g.hit.mean()), 4)) for y, g in df.groupby("year")}
    return r
if a.validate:
    files = {p: sorted(glob.glob(a.validate.format(pair=p.lower()))) for p in PAIRS}; d0, d1 = date(a.from_year, 1, 1), date(a.to_year, 12, 31); keep = None
else:
    files = {p: sorted(glob.glob(f"{ROOT}/data/history/{p.lower()}_20??.csv")) for p in PAIRS}; d0, d1 = date(2003, 1, 1), date(2019, 12, 31)
    for p in PAIRS: assert len(files[p]) == 17, f"{p}: expected 17 yearly files, found {len(files[p])}"
ev = []; plc = []
for p in PAIRS:
    b = load_live(p, files[p], keep_days=None); print(p, "loaded", b.n, "minutes", flush=True)
    V = BarsView(b, datetime(2100, 1, 1, tzinfo=timezone.utc))   # one view per pair; the signal functions read only data up to the decision minute (causality tested separately)
    ev += events(b, d0, d1, V=V)
    plc += placebo_events(b, d0, d1, "R1_placebo_L14", 14, "Europe/London", 1.0, thr_fixed=3.0, V=V) + placebo_events(b, d0, d1, "R1_placebo_L18", 18, "Europe/London", 1.0, thr_fixed=3.0, V=V)
    plc += placebo_events(b, d0, d1, "R2_placebo_1300", 13, "America/New_York", 1e-9, scale_mult=1.5, V=V) + placebo_events(b, d0, d1, "R2_placebo_1600", 16, "America/New_York", 1e-9, scale_mult=1.5, V=V)
E = pd.DataFrame(ev); P = pd.DataFrame(plc); out = dict(alpha=ALPHA, primary={}, descriptive={})
for rule in ("R1", "R2"):
    g = E[E.rule == rule]; s = summarize(g, rule)
    full = [y for y in range(2004, 2020)]; yrs_above = sum(1 for y in full if y in s.get("by_year", {}) and s["by_year"][y][1] > 0.5)
    pairs_above = sum(1 for v in s.get("by_pair", {}).values() if v[1] > 0.5)
    s["years_above_50"] = f"{yrs_above}/16"; s["pairs_above_50"] = f"{pairs_above}/3"
    if s["n"] < 500: s["verdict"] = "INCONCLUSIVE (n < 500)"
    else: s["verdict"] = "PASS" if (s["p_one_sided"] < ALPHA and pairs_above >= 2 and yrs_above >= 10) else "FAIL"
    s["eras"] = {nm: summarize(g[(g.year >= a0) & (g.year <= a1)], nm) for nm, a0, a1 in (("2003-07", 2003, 2007), ("2008-13", 2008, 2013), ("2014-19", 2014, 2019))}
    out["primary"][rule] = s
for tag in sorted(P.rule.unique()) if len(P) else []: out["descriptive"][tag] = summarize(P[P.rule == tag], tag)
if a.validate: print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk in ("n", "hit_rate", "mean_gross_pips", "p_one_sided", "by_pair", "verdict")} for k, v in out["primary"].items()}, indent=1, default=str)); sys.exit(0)
json.dump(out, open(f"{ROOT}/results/family16_results.json", "w"), indent=1, default=str); E.to_csv(f"{ROOT}/results/family16_events.csv", index=False)
print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "eras"} for k, v in out["primary"].items()}, indent=1, default=str)); print("eras:", json.dumps({k: {e: (x.get('n'), x.get('hit_rate')) for e, x in v["eras"].items()} for k, v in out["primary"].items()}, default=str)); print("placebos:", {k: (v.get("n"), round(v.get("hit_rate", 0), 4)) for k, v in out["descriptive"].items()})
