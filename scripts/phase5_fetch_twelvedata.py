"""Pull new 1-minute candles from Twelve Data into data/live/{pair}_1m_live.csv (research format; bid/ask built from mid +/- an assumed half-spread).
Needs the environment variable TWELVE_DATA_KEY. First run catches up from the end of the seeded history. Never fails the scheduler."""
import sys, os, time
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import datetime, timedelta, timezone
from forex_phase5.twelvedata_feed import fetch_range, SYMBOLS, credits_left, add_credits
from forex_phase5.live_feed import append_csv, last_time
key=os.environ.get("TWELVE_DATA_KEY")
if not key: print("TWELVE_DATA_KEY is not set"); sys.exit(0)
D=os.path.join(ROOT,"data","live"); os.makedirs(D,exist_ok=True); cf=os.path.join(D,"credits.json"); now=datetime.now(timezone.utc).replace(second=0,microsecond=0)
# Credit pacing (30 Dec 2026): the 5-minute timer would use ~860 credits a day against the free 800. Decisions sit on quarter-hours, so skip the fetch
# during minutes 10-14 of each quarter hour, unless the newest bar is already more than 12 minutes old. That cuts use by about a third.
def _paced_skip():
    if now.minute % 15 not in (10, 11, 12, 13, 14): return False
    ts=[last_time(os.path.join(D,f"{q.lower()}_1m_live.csv")) for q in SYMBOLS]
    return all(t is not None and (now-t).total_seconds()<=12*60 for t in ts)
if _paced_skip(): print("pacing: skipped this run to save daily credits"); sys.exit(0)
for p in SYMBOLS:
    path=os.path.join(D,f"{p.lower()}_1m_live.csv"); lt=last_time(path); start=(lt+timedelta(minutes=1)) if lt else now-timedelta(days=30)
    need=max(1,int((now-start).total_seconds()//60//4800)+1)
    if credits_left(cf,now)<need: print(f"{p}: skipped, daily credit cap reached"); continue
    try:
        rows,used=fetch_range(p,key,start,now); add_credits(cf,now,used); added=append_csv(path,rows); print(f"{p}: +{added} minutes, last {last_time(path)} ({used} request(s), {credits_left(cf,now)} credits left today)")
    except Exception as e:
        print(f"{p}: FETCH FAILED: {str(e)[:200]}".replace(key,"***"))
    time.sleep(1)
