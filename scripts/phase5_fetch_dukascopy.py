"""Pull new 1-minute bid/ask candles from Dukascopy's public datafeed into data/live/{pair}_1m_live.csv. No account, no token. Run before every tick.
The first run backfills 120 days, a little at a time: it stops after --budget-min minutes (default 7) and the next run continues where it stopped (each finished day is saved).
It never fails the scheduler: problems are printed and retried next time."""
import sys, os, time, argparse
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import datetime, timedelta, timezone
from forex_phase5.dukascopy_feed import fetch_day, INSTRUMENTS
from forex_phase5.live_feed import append_csv, last_time
ap=argparse.ArgumentParser(); ap.add_argument("--budget-min",type=float,default=7); ap.add_argument("--backfill-days",type=int,default=120); a=ap.parse_args()
t_end=time.time()+a.budget_min*60; os.makedirs(os.path.join(ROOT,"data","live"),exist_ok=True); now=datetime.now(timezone.utc)
# round-robin by day across pairs so all three advance together
pos={}
for p in INSTRUMENTS:
    path=os.path.join(ROOT,"data","live",f"{p.lower()}_1m_live.csv"); lt=last_time(path); pos[p]=(lt if lt else now-timedelta(days=a.backfill_days)).date()
added={p:0 for p in INSTRUMENTS}; failed={}
while time.time()<t_end:
    todo=[p for p in INSTRUMENTS if pos[p]<=now.date() and p not in failed]
    if not todo: break
    for p in todo:
        d=pos[p]; path=os.path.join(ROOT,"data","live",f"{p.lower()}_1m_live.csv")
        try:
            rows=fetch_day(p,datetime(d.year,d.month,d.day)); rows=[r for r in rows if r[0]<=now.strftime("%Y-%m-%d %H:%M")]
            added[p]+=append_csv(path,rows); pos[p]=d+timedelta(days=1); time.sleep(0.4)
        except Exception as e: failed[p]=f"{d}: {e}"
for p in INSTRUMENTS:
    path=os.path.join(ROOT,"data","live",f"{p.lower()}_1m_live.csv"); print(f"{p}: +{added[p]} minutes, last {last_time(path)}"+(f"  (stopped: {failed[p]})" if p in failed else "  (caught up)" if pos[p]>now.date() else "  (backfill continues next run)"))
