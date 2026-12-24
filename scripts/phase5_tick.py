"""Live tick. Run every few minutes (cron / Task Scheduler / any scheduler on a machine that receives the 1-minute files):
  python3 scripts/phase5_tick.py --data "/path/to/{pair}_1m_*.csv"
Scans for new signals (writes shadow predictions), settles finished ones, updates monitors, notifications and phase5_dashboard.html. Never trades."""
import sys, os, glob, argparse
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import datetime, timezone
from forex_phase5.delivery import Pusher
from forex_phase5 import build_status, render_text, render_html, ShadowRunner, Notifier, load_live, feed_status, render_dashboard
from forex_phase6 import KillSwitch, format_alert, AlertRefused
import numpy as np
ap=argparse.ArgumentParser(); ap.add_argument("--data",required=True); ap.add_argument("--db",default="forex_phase5_live.db"); ap.add_argument("--scores",default="forex_phase5_scores.jsonl")
ap.add_argument("--as-of",default=None,help="ISO UTC time; default now"); ap.add_argument("--out",default="phase5_dashboard.html"); a=ap.parse_args()
as_of=datetime.fromisoformat(a.as_of.replace("Z","+00:00")) if a.as_of else datetime.now(timezone.utc)
bars={}
for p in ("EURUSD","GBPUSD","USDJPY"):
    paths=sorted(glob.glob(a.data.format(pair=p.lower()))); 
    if not paths: sys.exit(f"no files for {p}")
    bars[p]=load_live(p,paths)
push=Pusher(os.path.join(ROOT,"phase5_alert_state.json")); n=Notifier(os.path.join(ROOT,"phase5_notifications.jsonl"),sinks=[push.sink]); _live=os.path.join(ROOT,"calendar","events_tier1_live.npy"); EV=np.load(_live if os.path.exists(_live) else os.path.join(ROOT,"calendar","events_tier1_epoch_min.npy"))
ks=KillSwitch(os.path.join(ROOT,"HALT"),os.path.join(ROOT,"phase6_killswitch.jsonl"),drawdown_pips=None)
R=ShadowRunner(os.path.join(ROOT,a.db),os.path.join(ROOT,a.scores),bars,n,lambda: datetime.now(timezone.utc) if not a.as_of else as_of,EV,killswitch=ks)
fs=[feed_status(bars[p],as_of) for p in bars]
for f in fs:
    if f["stale"]: n.send("feed_stale",f"{f['pair']} feed is stale",f"last bar {f['last_bar_utc']} ({f['lag_min']} min ago)")
why=ks.check(fs)
if why: n.send("integrity","KILL SWITCH TRIGGERED","; ".join(why))
made,_,st=R.tick(as_of)
for pr in made:
    try:
        txt_a=format_alert(pr,st.get(pr["rule"])); print(txt_a); (datetime.fromisoformat(pr["timestamp_utc"].replace("Z","+00:00"))>as_of-__import__("datetime").timedelta(minutes=15)) and push.push("signal",f"{pr['instrument']} {pr['rule']} {pr['direction']}",txt_a,key=pr["prediction_id"],tier=pr.get("tier"))
    except AlertRefused as e: n.send("integrity",f"alert refused {pr['prediction_id']}",str(e))
prob=R.integrity()
if prob: n.send("integrity","ledger problems",'; '.join(prob))
render_dashboard(R,fs,as_of,path=os.path.join(ROOT,a.out),calendar_end=datetime.fromtimestamp(float(EV.max())*60,tz=timezone.utc)); print("dashboard:",a.out)
cal_end=datetime.fromtimestamp(float(EV.max())*60,tz=timezone.utc)
S=build_status(R,fs,as_of,EV,ks,os.path.join(ROOT,"forex_phase5_search_log.jsonl"),cal_end)
txt=render_text(S); open(os.path.join(ROOT,"phase5_status.txt"),"w",encoding="utf-8").write(txt); open(os.path.join(ROOT,"phase5_status.html"),"w",encoding="utf-8").write(render_html(S))
print(); print(txt)
if push.enabled and as_of.hour>=12:      # once-a-day proof of life, so silence never means "dead"
    push.push("heartbeat","Tracker alive: "+S["head"][0],f"{S['head'][2]}\nScored events: {S['scored_total']} ({S['scored_today']} today). Needs you: "+("; ".join(S["needs"]) or "nothing"),key=as_of.strftime("%Y-%m-%d"))
