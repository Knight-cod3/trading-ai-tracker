"""Pull new 1-minute bid/ask candles from OANDA into data/live/{pair}_1m_live.csv (UTC, same columns as the research files). Run before every tick.
First run backfills 120 days. Needs the environment variable OANDA_TOKEN (and optionally OANDA_ENV = practice|live; default practice)."""
import sys, os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import datetime, timedelta, timezone
from forex_phase5.live_feed import fetch_range, append_csv, last_time, INSTRUMENTS
tok=os.environ.get("OANDA_TOKEN"); env=os.environ.get("OANDA_ENV","practice")
if not tok: sys.exit("OANDA_TOKEN is not set (see README_WINDOWS.md, step 3)")
os.makedirs(os.path.join(ROOT,"data","live"),exist_ok=True); now=datetime.now(timezone.utc).replace(second=0,microsecond=0)
for p in INSTRUMENTS:
    path=os.path.join(ROOT,"data","live",f"{p.lower()}_1m_live.csv"); lt=last_time(path); start=(lt+timedelta(minutes=1)) if lt else now-timedelta(days=120)
    try: rows=fetch_range(p,tok,start,now,env); added=append_csv(path,rows); print(f"{p}: +{added} minutes (last {last_time(path)})")
    except Exception as e: print(f"{p}: FETCH FAILED: {e}"); 
