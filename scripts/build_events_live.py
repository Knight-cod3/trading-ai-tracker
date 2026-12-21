"""Extend the news calendar for live use WITHOUT touching the locked research file: events_tier1_epoch_min.npy (research) + calendar/events_2027_extension.csv -> events_tier1_live.npy.
Same method as build_events.py: nominal time in the local zone, widened by +/- buffer minutes in 15-minute steps. Dates are the providers' published (some provisional) schedules; release times are assumptions as before."""
import csv, datetime as dt, os, sys
from zoneinfo import ZoneInfo
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); C = os.path.join(ROOT, "calendar")
base = np.load(os.path.join(C, "events_tier1_epoch_min.npy")); mins = set(); n = 0
for r in csv.DictReader(open(os.path.join(C, "events_2027_extension.csv"))):
    d = dt.date.fromisoformat(r["local_date"]); assert d.weekday() < 5, r
    hh, mm = map(int, r["time_local"].split(":")); t = dt.datetime.combine(d, dt.time(hh, mm), ZoneInfo(r["tz"])).astimezone(dt.timezone.utc); m = int(t.timestamp() // 60); n += 1
    for k in range(-int(r["buffer_min"]), int(r["buffer_min"]) + 1, 15): mins.add(m + k)
out = np.array(sorted(set(base.tolist()) | mins), dtype=np.int64); np.save(os.path.join(C, "events_tier1_live.npy"), out)
print("added events:", n, "| minutes:", len(base), "->", len(out), "| covers until", dt.datetime.fromtimestamp(int(out.max()) * 60, dt.timezone.utc).date())
