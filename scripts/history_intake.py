"""Intake check for uploaded history files: copies new uploads (csv or csv.gz named {pair}_1m_{year}) into data/history as {pair}_{year}.csv, validates them, and prints a coverage grid."""
import glob, re, gzip, shutil, os, sys
import pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, "data", "history"); os.makedirs(D, exist_ok=True)
U = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads"
for f in sorted(glob.glob(os.path.join(U, "*_1m_20??.csv*"))):
    m = re.search(r"([a-z]{6})_1m_(20\d\d)\.csv", os.path.basename(f))
    if not m: continue
    out = os.path.join(D, f"{m.group(1)}_{m.group(2)}.csv")
    if os.path.exists(out): continue
    if f.endswith(".gz"):
        with gzip.open(f, "rb") as a, open(out, "wb") as b: shutil.copyfileobj(a, b)
    else: shutil.copyfile(f, out)
rows = []; have = {}
for f in sorted(glob.glob(os.path.join(D, "*_20??.csv"))):
    pair, y = os.path.basename(f)[:6], int(os.path.basename(f)[7:11]); d = pd.read_csv(f, parse_dates=["time"])
    ok = ((d.bid_h >= d[["bid_o", "bid_c"]].max(axis=1) - 1e-9) & (d.bid_l <= d[["bid_o", "bid_c"]].min(axis=1) + 1e-9)).mean()
    bad = []
    if not d.time.is_monotonic_increasing: bad.append("unsorted")
    if d.time.duplicated().any(): bad.append("dups")
    if ok < 0.999: bad.append(f"ohlc {ok:.3f}")
    if int(d.time.dt.year.iloc[0]) != y or int(d.time.dt.year.iloc[-1]) != y: bad.append("year mismatch")
    if d.time.dt.date.nunique() < 150: bad.append(f"only {d.time.dt.date.nunique()} days")
    if d.isna().any().any(): bad.append("NaN")
    have[(pair, y)] = ("OK" if not bad else "BAD: " + ", ".join(bad)); rows.append((pair, y, len(d), round(float((d.ask_c - d.bid_c).mean() * (1e2 if pair.endswith("jpy") else 1e4)), 2), d.bid_c.min(), d.bid_c.max(), have[(pair, y)]))
print(pd.DataFrame(rows, columns="pair year rows spread_pips lo hi status".split()).to_string(index=False))
print("\nCoverage (OK = present and valid):")
years = range(2003, 2020)
for p in ("eurusd", "gbpusd", "usdjpy"): print(p, "".join("." if (p, y) not in have else ("x" if have[(p, y)] != "OK" else "#") for y in years), " missing:", [y for y in years if (p, y) not in have])
print("years: 2003..2019, # ok, . missing")
