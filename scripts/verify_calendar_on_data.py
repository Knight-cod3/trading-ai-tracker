"""Check sessions.is_market_open() against real 1-minute data. Usage: python verify_calendar_on_data.py file1.csv file2.csv ..."""
import sys, pandas as pd, numpy as np
from datetime import timezone
from zoneinfo import ZoneInfo
sys.path.insert(0, ".")
from forex_phase1.sessions import is_market_open
files = sys.argv[1:]
df = pd.concat([pd.read_csv(f, usecols=["time"], parse_dates=["time"]) for f in files]).sort_values("time")
t = df.time.dt.tz_localize("UTC")
ny = t.dt.tz_convert("America/New_York")
# vectorised copy of the rule, cross-checked against the scalar function on a sample below
wd, mins = ny.dt.weekday, ny.dt.hour * 60 + ny.dt.minute
open_ = (wd <= 3) | ((wd == 4) & (mins < 17*60)) | ((wd == 6) & (mins >= 17*60))
pos = np.random.default_rng(0).choice(len(t), 5000, replace=False)
mism = sum(is_market_open(t.iloc[i].to_pydatetime()) != bool(open_.iloc[i]) for i in pos)
print("scalar vs vectorised rule mismatches on 5000 random bars:", mism)
bars_outside = int((~open_).sum())
print(f"bars: {len(t):,}  | bars the calendar says are CLOSED: {bars_outside} ({bars_outside/len(t):.4%})")
if bars_outside:
    print("examples:", ny[~open_].dt.strftime('%a %Y-%m-%d %H:%M').head(8).tolist())
wk = (ny + pd.Timedelta(hours=7)).dt.to_period("W-SUN")
first = ny.groupby(wk).min(); last = ny.groupby(wk).max()
print("week OPEN  (NY weekday[0=Mon], time):", pd.Series([(x.dayofweek, x.strftime("%H:%M")) for x in first]).value_counts().head(4).to_dict())
print("week CLOSE (NY weekday, last bar)   :", pd.Series([(x.dayofweek, x.strftime("%H:%M")) for x in last]).value_counts().head(4).to_dict())
for name, m in (("winter Jan", 1), ("summer Jul", 7)):
    s_ = first[first.index.map(lambda p: p.start_time.month) == m]
    print(name, "weekly open, UTC hour:", pd.Series([x.tz_convert("UTC").hour for x in s_]).value_counts().to_dict())
