"""Pull new 1-minute bid/ask candles from Dukascopy's public datafeed into data/live/{pair}_1m_live.csv. No account, no token. Run before every tick.
First run backfills 120 days. Only days up to today (UTC) are requested; a missing file just means nothing new yet."""
import sys, os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import datetime, timedelta, timezone
from forex_phase5.dukascopy_feed import fetch_day, INSTRUMENTS
from forex_phase5.live_feed import append_csv, last_time
os.makedirs(os.path.join(ROOT,"data","live"),exist_ok=True); now=datetime.now(timezone.utc)
for p in INSTRUMENTS:
    path=os.path.join(ROOT,"data","live",f"{p.lower()}_1m_live.csv"); lt=last_time(path)
    d0=(lt if lt else now-timedelta(days=120)).date(); added=0; d=d0
    try:
        while d<=now.date():
            rows=fetch_day(p,datetime(d.year,d.month,d.day)); rows=[r for r in rows if r[0]<=now.strftime("%Y-%m-%d %H:%M")]
            added+=append_csv(path,rows); d+=timedelta(days=1)
        print(f"{p}: +{added} minutes (last {last_time(path)})")
    except Exception as e: print(f"{p}: FETCH FAILED on {d}: {e}")
