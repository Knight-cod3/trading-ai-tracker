"""Base rates of window moves reaching 5 / 10 / 25 / 50 pips (descriptive, no direction claim). Writes results/base_rates_10_25_50.csv and .md.
net = |mid close at window end - mid open at start|; touch = max(|high - open|, |low - open|) at any minute inside the window (either side).
Regime = tercile of the prior 20 weekdays' mean |net| for the same window and pair."""
import sys, os, glob, warnings, numpy as np, pandas as pd
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from forex_study.sim import PIP
from forex_study.panel import _is_open_ny
NY = ZoneInfo("America/New_York"); PAIRS = ("EURUSD", "GBPUSD", "USDJPY"); EPOCH = pd.Timestamp("1970-01-01")
WINS = {"ASIA 20-24": (20, 240), "LONDON 02-05": (2, 180), "NY 07-09": (7, 120), "LCLOSE 10-12": (10, 120)}
HIST = ROOT + "/data/history/"; UP = "/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
def files(p, y0, y1):
    f = []
    for y in range(y0, y1 + 1): f += (glob.glob(f"{HIST}{p.lower()}_{y}.csv") + glob.glob(f"{UP}*{p.lower()}_1m_{y}.csv"))[:1]
    return f
def load(fs):
    fr = []
    for f in fs:
        d = pd.read_csv(f); t = pd.to_datetime(d["time"]); d["m"] = ((t - EPOCH) // pd.Timedelta(minutes=1)).astype("int64"); fr.append(d)
    d = pd.concat(fr).drop_duplicates("m").sort_values("m"); t0 = int(d.m.iloc[0]); n = int(d.m.iloc[-1]) - t0 + 1; ix = d.m.values - t0; out = {}
    for k in "ohlc":
        x = np.full(n, np.nan); x[ix] = (d["bid_" + k].values + d["ask_" + k].values) / 2; out[k] = x
    return t0, out
def period(p, y0, y1, d1):
    t0, a = load(files(p, y0, y1)); pip = PIP[p]; n = len(a["o"]); rows = []
    days = [d for d in (date(y0, 1, 1) + timedelta(days=k) for k in range((d1 - date(y0, 1, 1)).days + 1)) if d.weekday() < 5]
    for wn, (h, L) in WINS.items():
        rec = []
        for d in days:
            u = datetime(d.year, d.month, d.day, h, 0, tzinfo=NY).astimezone(timezone.utc)
            if u.astimezone(NY).hour != h or not _is_open_ny(u): rec.append(None); continue
            i = int(u.timestamp() // 60) - t0
            if i < 1 or i + L >= n or np.isnan(a["o"][i]): rec.append(None); continue
            e = i + L - 1; net = abs(a["c"][e] - a["o"][i]) / pip
            hi = np.nanmax(a["h"][i:i + L]); lo = np.nanmin(a["l"][i:i + L]); tc = max(hi - a["o"][i], a["o"][i] - lo) / pip
            if np.isnan(net) or np.isnan(tc): rec.append(None); continue
            rec.append((net, tc))
        nets = np.array([r[0] if r else np.nan for r in rec])
        for k, r in enumerate(rec):
            if not r: continue
            hist = nets[max(0, k - 20):k]; hist = hist[~np.isnan(hist)]
            rows.append(dict(pair=p, window=wn, year=days[k].year, net=r[0], touch=r[1], prior=float(hist.mean()) if len(hist) >= 10 else np.nan))
    return pd.DataFrame(rows)
def table(df, keys):
    g = df.groupby(keys); o = g.agg(n=("net", "size"), **{f"net{k}": ("net", lambda x, k=k: (x >= k).mean()) for k in (5, 10, 25, 50)}, **{f"touch{k}": ("touch", lambda x, k=k: (x >= k).mean()) for k in (5, 10, 25, 50)}).reset_index()
    return o.round(3)
out = []
for lab, y0, y1, d1 in (("2003-2019", 2003, 2019, date(2019, 12, 31)), ("2020-2026", 2020, 2026, date(2026, 12, 11))):
    D = pd.concat([period(p, y0, y1, d1) for p in PAIRS]); D["period"] = lab
    D["regime"] = D.groupby(["pair", "window", "period"]).prior.transform(lambda x: pd.qcut(x, 3, labels=["quiet", "normal", "busy"], duplicates="drop")); out.append(D)
D = pd.concat(out); T = table(D, ["period", "window", "pair"]); R = table(D.dropna(subset=["regime"]), ["period", "window", "regime"])
T.to_csv(ROOT + "/results/base_rates_10_25_50.csv", index=False); R.to_csv(ROOT + "/results/base_rates_10_25_50_by_regime.csv", index=False)
def md(t, cols):
    s = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    for r in t.itertuples(index=False): s += "| " + " | ".join((f"{v:.0%}" if isinstance(v, float) else str(v)) for v in r) + " |\n"
    return s
hdr = ["period", "window", "pair", "n", "net 5+", "net 10+", "net 25+", "net 50+", "touch 5+", "touch 10+", "touch 25+", "touch 50+"]
open(ROOT + "/results/base_rates_10_25_50.md", "w").write("# How often a window moves 5 / 10 / 25 / 50 pips (either direction, no direction claim)\n\nnet = start-to-end move of the window; touch = furthest the price got from the start at any minute (either side). Descriptive; mid prices.\n\n" + md(T, hdr) + "\n## By volatility regime (prior 20 weekdays' mean net move, terciles)\n\n" + md(R, ["period", "window", "regime", "n", "net 5+", "net 10+", "net 25+", "net 50+", "touch 5+", "touch 10+", "touch 25+", "touch 50+"]))
print(open(ROOT + "/results/base_rates_10_25_50.md").read())
