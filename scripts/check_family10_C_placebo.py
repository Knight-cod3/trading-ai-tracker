"""POST-HOC robustness check of Family 10 model C (exploratory, not pre-registered): same construction at other clock times, and with a 1-minute gap."""
import sys, glob, numpy as np, pandas as pd; sys.path.insert(0,'.')
from datetime import date, timedelta
from forex_study.bars import load_pair
from forex_study.sim import PIP, local_to_utc_minute
from forex_study.panel import _is_open_ny
from forex_study import models10 as M
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
res={}
for p in ("EURUSD","GBPUSD","USDJPY"):
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True); a=b.a; pip=PIP[p]; n=b.n
    mo=(a["bid_o"]+a["ask_o"])/2/pip
    def run(getu,gap):
        h=[]; d=date(2020,1,1)
        while d<=date(2026,12,11):
            u=getu(d)
            if u is not None and u.weekday()<5 and _is_open_ny(u):
                i=b.index_of(u)
                if i>=3000 and i+31+gap<n:
                    x0,x1,x2=mo[i-30],mo[i],mo[i+gap+30]
                    xg=mo[i+gap]
                    if not np.isnan([x0,x1,x2,xg]).any():
                        mv=x1-x0; fw=x2-xg
                        if abs(mv)>=3 and abs(fw)>=1: h.append(int(-np.sign(mv)==np.sign(fw)))
            d+=timedelta(days=1)
        return h
    for label,getu in (("fix 16:00 London",M.london_fix_utc),)+tuple((f"{hh}:00 NY",(lambda d,hh=hh: local_to_utc_minute(d,f"{hh}:00"))) for hh in ("03","05","08","10","12","14")):
        for gap in (0,1):
            h=run(getu,gap); res.setdefault((label,gap),[]).extend(h)
for (l,g),h in res.items(): print(f"{l:18s} gap={g}  n={len(h):5d}  reversal hit={np.mean(h):.4f}")
