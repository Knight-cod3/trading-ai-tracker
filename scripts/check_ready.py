"""Exit 0 only if all three live files exist, reach within 2 days of now and cover at least --min-days days. Used so ticks start only after the backfill finished."""
import sys, os, argparse, csv
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import datetime, timezone, timedelta
from forex_phase5.live_feed import last_time
ap=argparse.ArgumentParser(); ap.add_argument("--min-days",type=int,default=100); a=ap.parse_args(); ok=True
for p in ("eurusd","gbpusd","usdjpy"):
    path=os.path.join(ROOT,"data","live",f"{p}_1m_live.csv")
    if not os.path.exists(path): print(p,"missing"); ok=False; continue
    with open(path) as f: f.readline(); first=datetime.fromisoformat(f.readline().split(",")[0].replace(" ","T")+":00+00:00")
    lt=last_time(path); span=(lt-first).days; fresh=(datetime.now(timezone.utc)-lt)<timedelta(days=3)
    print(f"{p}: {span} days, last {lt}"); ok&=(span>=a.min_days and fresh)
sys.exit(0 if ok else 1)
