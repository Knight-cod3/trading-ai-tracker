"""Family 19 - time-of-day sweep of three window strategies (S1 Donchian continuation, S2 move away from nearest prior-day high/low, S3 prior-H4 bias continuation)
at every NY start hour, 120-minute windows. T1 discovery 2003-2019 (Bonferroni 72); T2 confirmation 2020-2026 on passed cells only. One shot, locked.
--validate: mechanics check on a small seen slice (no lock, nothing written)."""
import sys, glob, json, hashlib, os, warnings, argparse, numpy as np, pandas as pd
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
ap = argparse.ArgumentParser(); ap.add_argument("--validate", action="store_true"); ap.add_argument("--years", default=None); ap.add_argument("--pairs", default="EURUSD,GBPUSD,USDJPY"); a = ap.parse_args()
if not a.validate:
    lp = f"{ROOT}/preregistration/family19_v1.0_LOCKED.json"; raw = open(lp).read(); pre = json.loads(raw)
    assert hashlib.sha256(raw.encode()).hexdigest() == open(lp.replace(".json", ".sha256")).read().split()[0], "LOCK MISMATCH"
    for k, v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}", "rb").read()).hexdigest() == v, f"CODE CHANGED {k}"
    mk = f"{ROOT}/preregistration/RUN_STARTED_family19.txt"; assert not os.path.exists(mk), "already run"; open(mk, "w").write("started\n"); print("lock verified", flush=True)
from forex_study import models10 as M10, trend_pullback as tp
from forex_study.sim import PIP
from forex_study.panel import _is_open_ny
NY = ZoneInfo("America/New_York"); PAIRS = tuple(a.pairs.split(",")); rng = np.random.default_rng(20261227); L = 120; REACH = (5, 10, 25, 50)
HIST = "/home/claude/forex_research/data/history/"; UP = "/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; EPOCH = pd.Timestamp("1970-01-01"); STRATS = ("S1_donchian", "S2_away_pdhl", "S3_h4_bias")
def boot(hit, days, B=10000):
    ud, inv = np.unique(days, return_inverse=True); s = np.bincount(inv, hit - 0.5); c = np.bincount(inv); idx = rng.integers(0, len(ud), (B, len(ud))); m = s[idx].sum(1) / c[idx].sum(1); return float((m <= 0).mean())
def pfiles(pair, y0, y1):
    fs = []
    for y in range(y0, y1 + 1): fs += (glob.glob(f"{HIST}{pair.lower()}_{y}.csv") + glob.glob(f"{UP}*{pair.lower()}_1m_{y}.csv"))[:1]
    return fs
def load(fs):
    fr = []
    for f in fs:
        d = pd.read_csv(f); t = pd.to_datetime(d["time"]); d["m"] = ((t - EPOCH) // pd.Timedelta(minutes=1)).astype("int64"); fr.append(d)
    d = pd.concat(fr).drop_duplicates("m").sort_values("m"); t0 = int(d.m.iloc[0]); n = int(d.m.iloc[-1]) - t0 + 1; ix = d.m.values - t0; arr = {}
    for c in ("bid_o", "bid_h", "bid_l", "bid_c", "ask_o", "ask_h", "ask_l", "ask_c"):
        x = np.full(n, np.nan); x[ix] = d[c].values; arr[c] = x
    return t0, arr
def end_idx(df, freq, t0):
    start = pd.DatetimeIndex(df.key) + pd.Timedelta(hours=17) if freq in ("4h", "1D") else pd.DatetimeIndex(df.key)
    end_wall = start + pd.Timedelta(freq if freq != "1D" else "1D")
    eu = end_wall.tz_localize("America/New_York", ambiguous=False, nonexistent="shift_forward").tz_convert("UTC")
    return ((eu - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(minutes=1)).to_numpy() - t0   # bar is complete at minute index i when end_idx <= i
def run_period(pair, files, d0, d1):
    t0, arr = load(files); pip = PIP[pair]; n = len(arr["bid_o"]); B = tp.bars_tf(arr, t0, ("1h", "4h", "1D"))
    H1, H4, D1 = B["1h"], B["4h"], B["1D"]; e1, e4, ed = end_idx(H1, "1h", t0), end_idx(H4, "4h", t0), end_idx(D1, "1D", t0)
    h1h, h1l, h1c = H1.h.values / pip, H1.l.values / pip, H1.c.values / pip; mo = (arr["bid_o"] + arr["ask_o"]) / 2 / pip; mc = (arr["bid_c"] + arr["ask_c"]) / 2 / pip; rows = []
    days = [d for d in (d0 + timedelta(days=k) for k in range((d1 - d0).days + 1)) if d.weekday() < 5]
    for d in days:
        for h in range(24):
            u = datetime(d.year, d.month, d.day, h, 0, tzinfo=NY).astimezone(timezone.utc)
            if u.astimezone(NY).hour != h or not _is_open_ny(u): continue
            i = int(u.timestamp() // 60) - t0
            if i < 5000 or i + L >= n or np.isnan(mo[i]) or np.isnan(mc[i + L - 1]): continue
            net = mc[i + L - 1] - mo[i]
            if abs(net) < 5.0: continue
            calls = {}
            j = int(np.searchsorted(e1, i, side="right")) - 1
            if j >= 30:
                dd = M10.donchian_dir(h1h, h1l, h1c, j)
                if dd != 0: calls["S1_donchian"] = dd
            jd = int(np.searchsorted(ed, i, side="right")) - 1
            if jd >= 1:
                Hh, Ll = D1.h.values[jd] / pip, D1.l.values[jd] / pip; p0 = mo[i]
                up = Hh - p0 if Hh > p0 else np.inf; dn = p0 - Ll if Ll < p0 else np.inf
                if np.isfinite(up) and np.isfinite(dn): calls["S2_away_pdhl"] = -1 if up < dn else 1
            k = int(np.searchsorted(e4, i, side="right")) - 1
            if k >= 1:
                b = np.sign(H4.c.values[k] - H4.o.values[k])
                if b != 0: calls["S3_h4_bias"] = int(b)
            for s, c in calls.items():
                g = c * net; rows.append(dict(strat=s, pair=pair, day=d, year=d.year, hour=h, hit=int(np.sign(net) == c), gross=float(g), **{f"r{t}": int(g >= t) for t in REACH}))
    return rows
def cell(df): return dict(n=int(len(df)), hit_rate=round(float(df.hit.mean()), 4), mean_gross=round(float(df.gross.mean()), 3), p=boot(df.hit.values.astype(float), df.day.astype(str).values) if len(df) >= 30 else None, reach={t: round(float(df[f"r{t}"].mean()), 4) for t in REACH})
if a.validate:
    y0, y1 = map(int, a.years.split("-")); r = []
    for p in PAIRS: r += run_period(p, pfiles(p, y0, y1), date(y0, 1, 1), date(y1, 12, 31))
    df = pd.DataFrame(r); print(len(df)); print(df.groupby("strat").agg(n=("hit", "size"), hit=("hit", "mean"), gross=("gross", "mean")).round(3)); sys.exit(0)
t1, t2 = [], []
for p in PAIRS:
    t1 += run_period(p, pfiles(p, 2003, 2019), date(2003, 1, 1), date(2019, 12, 31)); print(p, "T1 done", flush=True)
    t2 += run_period(p, pfiles(p, 2020, 2026), date(2020, 1, 1), date(2026, 12, 11)); print(p, "T2 done", flush=True)
T1, T2 = pd.DataFrame(t1), pd.DataFrame(t2); ALPHA1 = 0.05 / 72; out = {"alpha_T1": ALPHA1, "T1": {}, "T2": {}}; passed = []
for (s, h), g in T1.groupby(["strat", "hour"]):
    c = cell(g); c["by_pair"] = {p: (int(len(x)), round(float(x.hit.mean()), 4)) for p, x in g.groupby("pair")}; c["passes_T1"] = bool(c["p"] is not None and c["p"] < ALPHA1 and c["hit_rate"] > 0.5); out["T1"][f"{s}|{h}"] = c
    if c["passes_T1"]: passed.append((s, h))
ALPHA2 = 0.05 / max(1, len(passed)); out["n_passed_T1"] = len(passed); out["alpha_T2"] = ALPHA2
for s, h in passed:
    g = T2[(T2.strat == s) & (T2.hour == h)]; c = cell(g) if len(g) else dict(n=0)
    if len(g):
        c["by_pair"] = {p: (int(len(x)), round(float(x.hit.mean()), 4)) for p, x in g.groupby("pair")}; ab = sum(1 for v in c["by_pair"].values() if v[1] > 0.5); c["pairs_above_50"] = f"{ab}/3"
        c["verdict"] = "PASS" if (c["p"] is not None and c["p"] < ALPHA2 and c["hit_rate"] > 0.5 and ab >= 2) else "FAIL"
    out["T2"][f"{s}|{h}"] = c
json.dump(out, open(f"{ROOT}/results/family19_results.json", "w"), indent=1, default=str); pd.concat([T1.assign(test="T1"), T2.assign(test="T2")]).to_csv(f"{ROOT}/results/family19_events.csv", index=False)
best = sorted(((v["p"] if v["p"] is not None else 1, k, v["n"], v["hit_rate"]) for k, v in out["T1"].items()))[:12]
print("T1 cells:", len(out["T1"]), "passed:", len(passed), passed); print("lowest-p T1 cells:", best); print("T2:", {k: (v.get("n"), v.get("hit_rate"), v.get("pairs_above_50"), v.get("verdict")) for k, v in out["T2"].items()})
