"""Live reversal-tilt check for the London 4 PM fix. Usage: python3 fix_tilt_now.py --date YYYY-MM-DD --data "/path/*{pair}_1m_20*.csv"
Run it at (or just before) the fix time; it needs 1-minute data up to the fix minute. Prints the fix time in NY, the prior 15/30-minute move per pair,
and the tilt (a reversal call only if the move is >= 3 pips). Small tilt (about 53%), not a standalone signal."""
import sys, os, glob, argparse, numpy as np
from datetime import date
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP
from forex_study import models10 as M
ap=argparse.ArgumentParser(); ap.add_argument("--date",required=True); ap.add_argument("--data",required=True); a=ap.parse_args()
d=date.fromisoformat(a.date); u=M.london_fix_utc(d)
from zoneinfo import ZoneInfo
print(f"Fix 16:00 London = {u.astimezone(ZoneInfo('America/New_York')):%H:%M} New York on {d}")
for p in ("EURUSD","GBPUSD","USDJPY"):
    paths=sorted(glob.glob(a.data.format(pair=p.lower())))
    if not paths: print(p,"no data files"); continue
    b=load_pair(p,paths,stage="holdout",unlock_holdout=True); i=b.index_of(u); pip=PIP[p]
    if i<0: print(p,"data does not reach the fix minute"); continue
    mo=(b.a["bid_o"]+b.a["ask_o"])/2/pip; row=[]
    for lb in (15,30):
        mv=mo[i]-mo[i-lb]; call="no tilt (move under 3 pips)" if abs(mv)<3 else ("expect DOWN (reversal)" if mv>0 else "expect UP (reversal)")
        row.append(f"{lb}m move {mv:+.1f} pips -> {call}")
    print(p,"|"," | ".join(row))
