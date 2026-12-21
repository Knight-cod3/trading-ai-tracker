"""Pull new 1-minute bid/ask candles from Dukascopy's public datafeed into data/live/{pair}_1m_live.csv. No account, no token. Run before every tick.
The first run backfills 120 days a little at a time: each pair stops after --budget-min minutes and the next run continues (each finished day is saved).
It never fails the scheduler: problems are printed and retried next time."""
import sys, os, time, argparse
from concurrent.futures import ThreadPoolExecutor
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import datetime, timedelta, timezone
from forex_phase5.dukascopy_feed import fetch_day, INSTRUMENTS
from forex_phase5.live_feed import append_csv, last_time
ap=argparse.ArgumentParser(); ap.add_argument("--budget-min",type=float,default=7); ap.add_argument("--backfill-days",type=int,default=105); a=ap.parse_args()
t_end=time.time()+a.budget_min*60; os.makedirs(os.path.join(ROOT,"data","live"),exist_ok=True); now=datetime.now(timezone.utc)
def work(p):
    path=os.path.join(ROOT,"data","live",f"{p.lower()}_1m_live.csv"); lt=last_time(path); d=(lt if lt else now-timedelta(days=a.backfill_days)).date(); added=0; err=None
    while d<=now.date() and time.time()<t_end:
        try:
            rows=fetch_day(p,datetime(d.year,d.month,d.day)); rows=[r for r in rows if r[0]<=now.strftime("%Y-%m-%d %H:%M")]
            added+=append_csv(path,rows); d+=timedelta(days=1); time.sleep(0.3)
        except Exception as e: err=f"{d}: {e}"; break
    state="caught up" if d>now.date() else ("stopped: "+err if err else "backfill continues next run")
    return f"{p}: +{added} minutes, last {last_time(path)}  ({state})"
with ThreadPoolExecutor(3) as ex:
    for line in ex.map(work,INSTRUMENTS): print(line)
