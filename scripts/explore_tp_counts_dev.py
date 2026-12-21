"""Candidate COUNTS only (no outcomes), development stage: swing version (D1/H4/H1) and scaled version (H4/H1/M15)."""
import sys, glob, numpy as np; sys.path.insert(0,'.')
from forex_study.bars import load_pair
from forex_study import trend_pullback as tp
from forex_study.sim import PIP
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
ev=np.load("calendar/events_tier1_epoch_min.npy")
for pair in ("eurusd","gbpusd","usdjpy"):
    b=load_pair(pair.upper(),sorted(glob.glob(D+f"*{pair}_1m_20*.csv")),stage="development")
    B=tp.bars_tf(b.a,b.t0,("1D","4h","1h","15min"))
    for name,fr,p in (("scaled",("4h","1h","15min"),dict(tp.P_DEFAULT,close_in_zone=False,lookahead=96,time_mode="windows",max_hold_min=480)),):
        c=tp.find_candidates(B[fr[0]],B[fr[1]],B[fr[2]],p)
        ok=[x for x in c if tp.session_ok(b.t0+x["entry_idx"],ev,p)]
        atrp=np.median([x["atr"] for x in c])/PIP[pair.upper()]
        print(pair,name,"cands",len(c),"after time/news",len(ok),"median leg-frame ATR pips",round(atrp,1))
