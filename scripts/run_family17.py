"""Family 17 - generic 30-minute reversal after large moves, every NY hour. T1 2003-2019 mid; T2 2020-2026 real bid/ask. One shot, locked.
--validate: mechanics check on a small seen slice (no lock, nothing written)."""
import sys, glob, json, hashlib, os, warnings, argparse, numpy as np, pandas as pd
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
ap = argparse.ArgumentParser(); ap.add_argument("--validate", action="store_true"); ap.add_argument("--years", default=None); ap.add_argument("--pairs", default="EURUSD,GBPUSD,USDJPY"); a = ap.parse_args()
if not a.validate:
    lp = f"{ROOT}/preregistration/family17_v1.0_LOCKED.json"; raw = open(lp).read(); pre = json.loads(raw)
    assert hashlib.sha256(raw.encode()).hexdigest() == open(lp.replace(".json", ".sha256")).read().split()[0], "LOCK MISMATCH"
    for k, v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}", "rb").read()).hexdigest() == v, f"CODE CHANGED {k}"
    mk = f"{ROOT}/preregistration/RUN_STARTED_family17.txt"; assert not os.path.exists(mk), "already run"; open(mk, "w").write("started\n"); print("lock verified", flush=True)
from forex_study.sim import PIP
from forex_study.panel import _is_open_ny
NY = ZoneInfo("America/New_York"); PAIRS = tuple(a.pairs.split(",")); rng = np.random.default_rng(20261226); ALPHA = 0.025
HIST = "/home/claude/forex_research/data/history/"; UP = "/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
EPOCH = pd.Timestamp("1970-01-01")
def boot(v, days, B=10000, hit=True):
    ud, inv = np.unique(days, return_inverse=True); s = np.bincount(inv, v - (0.5 if hit else 0.0)); c = np.bincount(inv); idx = rng.integers(0, len(ud), (B, len(ud))); m = s[idx].sum(1) / c[idx].sum(1); return float((m <= 0).mean())
def load_arrays(files):
    fr = []
    for f in files:
        d = pd.read_csv(f); t = pd.to_datetime(d["time"]); d["m"] = ((t - EPOCH) // pd.Timedelta(minutes=1)).astype("int64"); fr.append(d[["m", "bid_o", "ask_o"]])
    d = pd.concat(fr).drop_duplicates("m").sort_values("m"); t0 = int(d.m.iloc[0]); n = int(d.m.iloc[-1]) - t0 + 1
    bid = np.full(n, np.nan); ask = np.full(n, np.nan); ix = d.m.values - t0; bid[ix] = d.bid_o.values; ask[ix] = d.ask_o.values
    return t0, bid, ask
def run_period(pair, files, d0, d1, real_costs):
    t0, bid, ask = load_arrays(files); pip = PIP[pair]; mid = (bid + ask) / 2; n = len(mid); rows = []
    days = [d0 + timedelta(days=k) for k in range((d1 - d0).days + 1)]; days = [d for d in days if d.weekday() < 5]
    M = np.full((len(days), 24), np.nan); S = {}   # S[(di,h)] = (i, mv)
    for di, d in enumerate(days):
        for h in range(24):
            u = datetime(d.year, d.month, d.day, h, 0, tzinfo=NY).astimezone(timezone.utc)
            if u.astimezone(NY).hour != h or not _is_open_ny(u): continue
            i = int(u.timestamp() // 60) - t0
            if i < 30 or i + 30 >= n: continue
            x1, x0 = mid[i], mid[i - 30]
            if np.isnan(x1) or np.isnan(x0): continue
            M[di, h] = abs(x1 - x0) / pip; S[(di, h)] = (i, (x1 - x0) / pip)
    for (di, h), (i, mv) in S.items():
        hist = M[max(0, di - 40):di, h]; hist = hist[~np.isnan(hist)]
        if len(hist) < 20: continue
        base = float(hist.mean())
        if base <= 0 or abs(mv) < 1.5 * base: continue
        fw = (mid[i + 30] - mid[i]) / pip
        if np.isnan(fw) or fw == 0: continue
        call = -1 if mv > 0 else 1; net = np.nan
        if real_costs:
            if call == 1: net = (bid[i + 30] - ask[i]) / pip
            else: net = (bid[i] - ask[i + 30]) / pip
        rows.append(dict(pair=pair, day=days[di], year=days[di].year, hour=h, ratio=abs(mv) / base, hit=int(np.sign(fw) == call), gross=float(call * fw), net=float(net)))
    return rows
def summ(df, label, costs=False):
    n = len(df)
    if n == 0: return dict(label=label, n=0)
    r = dict(label=label, n=n, hit_rate=float(df.hit.mean()), mean_gross_pips=float(df.gross.mean()))
    r["p_hit_one_sided"] = boot(df.hit.values.astype(float), df.day.astype(str).values) if n >= 30 else None
    if costs:
        r["mean_net_pips"] = float(df.net.mean()); r["mean_spread_cost_pips"] = float(df.gross.mean() - df.net.mean())
        r["p_net_gt0_one_sided"] = boot(df.net.values, df.day.astype(str).values, hit=False) if n >= 30 else None
    r["by_pair"] = {p: (int(len(g)), round(float(g.hit.mean()), 4), round(float(g.net.mean()), 3) if costs else None) for p, g in df.groupby("pair")}
    return r
def desc(df, costs):
    o = {}
    o["by_hour"] = {int(h): (int(len(g)), round(float(g.hit.mean()), 4), round(float(g.net.mean()), 3) if costs else round(float(g.gross.mean()), 3)) for h, g in df.groupby("hour")}
    bk = pd.cut(df.ratio, [1.5, 2, 3, 1e9], right=False, labels=["1.5-2x", "2-3x", "3x+"])
    o["by_size"] = {str(k): (int(len(g)), round(float(g.hit.mean()), 4), round(float(g.net.mean()), 3) if costs else round(float(g.gross.mean()), 3)) for k, g in df.groupby(bk, observed=True)}
    o["by_year"] = {int(y): (int(len(g)), round(float(g.hit.mean()), 4)) for y, g in df.groupby("year")}
    return o
def pfiles(pair, y0, y1):
    fs = []
    for y in range(y0, y1 + 1):
        g = glob.glob(f"{HIST}{pair.lower()}_{y}.csv") + glob.glob(f"{UP}*{pair.lower()}_1m_{y}.csv"); fs += g[:1]
    return fs
if a.validate:
    y0, y1 = map(int, a.years.split("-")); r = []
    for p in PAIRS: r += run_period(p, pfiles(p, y0, y1), date(y0, 1, 1), date(y1, 12, 31), y0 >= 2020)
    df = pd.DataFrame(r); print(json.dumps(summ(df, "validate", y0 >= 2020), default=str, indent=1)); print(json.dumps(desc(df, y0 >= 2020), default=str)); sys.exit(0)
t1, t2 = [], []
for p in PAIRS:
    f1 = pfiles(p, 2003, 2019); f2 = pfiles(p, 2020, 2026); assert len(f1) == 17 and len(f2) == 7, (p, len(f1), len(f2))
    t1 += run_period(p, f1, date(2003, 1, 1), date(2019, 12, 31), False); print(p, "T1 done", flush=True)
    t2 += run_period(p, f2, date(2020, 1, 1), date(2026, 12, 11), True); print(p, "T2 done", flush=True)
T1, T2 = pd.DataFrame(t1), pd.DataFrame(t2); out = {"alpha": ALPHA}
s1 = summ(T1, "T1", False); ab = sum(1 for v in s1["by_pair"].values() if v[1] > 0.5); s1["pairs_above_50"] = f"{ab}/3"
s1["verdict"] = "PASS" if (s1["p_hit_one_sided"] < ALPHA and ab >= 2) else "FAIL"; s1["descriptive"] = desc(T1, False)
s2 = summ(T2, "T2", True); s2["verdict"] = "PASS" if (s2["p_hit_one_sided"] < ALPHA and s2["mean_net_pips"] > 0) else "FAIL"; s2["descriptive"] = desc(T2, True)
out["T1"] = s1; out["T2"] = s2
json.dump(out, open(f"{ROOT}/results/family17_results.json", "w"), indent=1, default=str); pd.concat([T1.assign(test="T1"), T2.assign(test="T2")]).to_csv(f"{ROOT}/results/family17_events.csv", index=False)
print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "descriptive"} for k, v in (("T1", s1), ("T2", s2))}, indent=1, default=str))
