"""Replay check (NOT evidence): runs the full live pipeline (scan -> ledger -> settle -> scorebook -> dashboard) over past data with an injected clock, ticking every 15 minutes.
Usage: python3 scripts/phase5_replay_check.py 2026-11-30 2026-12-11"""
import sys, os, glob, json, tempfile, time, warnings, numpy as np
warnings.filterwarnings("ignore")
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import datetime, timedelta, timezone, date
from forex_phase5 import ShadowRunner, Notifier, load_live, feed_status, render_dashboard
D="/mnt/user-data/attachments/*/*{pair}_1m_20*.csv"; PAIRS=("EURUSD","GBPUSD","USDJPY")
A=date.fromisoformat(sys.argv[1]); Z=date.fromisoformat(sys.argv[2]); EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy")
bars={p:load_live(p,sorted(glob.glob(D.format(pair=p.lower()))),keep_days=None) for p in PAIRS}
tmp=tempfile.mkdtemp(); clk=[datetime(A.year,A.month,A.day,tzinfo=timezone.utc)]; clock=lambda: clk[0]
n=Notifier(os.path.join(tmp,"n.jsonl"),console=False,clock=clock); R=ShadowRunner(os.path.join(tmp,"r.db"),os.path.join(tmp,"s.jsonl"),bars,n,clock,EV,start=A)
t=datetime(A.year,A.month,A.day,tzinfo=timezone.utc)+timedelta(seconds=70); end=datetime(Z.year,Z.month,Z.day,23,59,tzinfo=timezone.utc)+timedelta(hours=6); t0=time.time(); ticks=0
while t<=end:
    if t.weekday()<5 or (t.weekday()==6 and t.hour>=21):
        clk[0]=t; R.tick(t,days_back=1); ticks+=1
    t+=timedelta(minutes=15)
clk[0]=end+timedelta(hours=12); R.tick(clk[0],days_back=0)      # final settle
print(f"ticks {ticks} in {time.time()-t0:.0f}s | integrity: {R.integrity() or 'ok'}")
st=R.standings(); print(json.dumps({k:dict(n=v['n'],rate=None if v['rate'] is None else round(v['rate'],3),net=None if v['mean_net'] is None else round(v['mean_net'],2),unofficial=v['unofficial']) for k,v in st.items()}))
rows=R.scores.rows(); print("scored",len(rows),"| unofficial",sum(1 for r in rows if not r["official"]),"| ledger predictions",len(rows))
fs=[feed_status(bars[p],datetime(2026,12,11,21,0,tzinfo=timezone.utc)) for p in PAIRS]
render_dashboard(R,fs,datetime(2026,12,11,21,0,tzinfo=timezone.utc),is_replay=True,path=os.path.join(ROOT,"results","phase5_dashboard_REPLAY.html"),calendar_end=datetime.fromtimestamp(float(EV.max())*60,tz=timezone.utc))
