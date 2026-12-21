"""Forward check of the 4 PM London fix reversal (model C and its 15-minute variant) on data AFTER 2026-12-11 (never used in any test).
Usage: python3 fix_reversal_forward_check.py --data "/path/*{pair}_1m_20*.csv"  [--start 2026-12-12]
Reports the running hit rate and how many more events are needed. Needs ~960 events (~1.3 years, 3 pairs) to detect 54% vs 50% with 80% power."""
import sys, os, glob, argparse, numpy as np
from datetime import date, timedelta
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP
from forex_study.panel import _is_open_ny
from forex_study import models10 as M
ap=argparse.ArgumentParser(); ap.add_argument("--data",required=True); ap.add_argument("--start",default="2026-12-12"); a=ap.parse_args()
d0=date.fromisoformat(a.start); res={"C (30m before, 30m after)":[], "C15 (15m before, 30m after)":[]}
for p in ("EURUSD","GBPUSD","USDJPY"):
    paths=sorted(glob.glob(a.data.format(pair=p.lower())))
    if not paths: sys.exit(f"no files for {p}")
    b=load_pair(p,paths,stage="holdout",unlock_holdout=True); pip=PIP[p]; mo=(b.a["bid_o"]+b.a["ask_o"])/2/pip; d=d0
    last=b.t0+b.n
    while d<=date.today():
        u=M.london_fix_utc(d)
        if u.weekday()<5 and _is_open_ny(u):
            i=b.index_of(u)
            if i>=60 and i+31<b.n:
                for name,lb in (("C (30m before, 30m after)",30),("C15 (15m before, 30m after)",15)):
                    x0,x1,x2=mo[i-lb],mo[i],mo[i+30]
                    if not np.isnan([x0,x1,x2]).any() and abs(x1-x0)>=3 and abs(x2-x1)>=1: res[name].append(int(-np.sign(x1-x0)==np.sign(x2-x1)))
        d+=timedelta(days=1)
for k,v in res.items():
    n=len(v); h=np.mean(v) if n else float("nan"); z=(h-.5)/np.sqrt(.25/n) if n else float("nan")
    print(f"{k}: events={n}  hit={h:.3f}  z={z:.2f}   (events still needed for a clean read: ~{max(0,960-n)})")
