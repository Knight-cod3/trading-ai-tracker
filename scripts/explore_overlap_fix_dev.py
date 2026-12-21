import sys, glob, numpy as np
from datetime import date, timedelta
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP, local_to_utc_minute
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="development"); a=b.a; pip=PIP[pair]
    mo=(a["bid_o"]+a["ask_o"])/2/pip
    def px(d,hhmm):
        u=local_to_utc_minute(d,hhmm)
        if u is None: return np.nan
        i=b.index_of(u)
        if i<0: return np.nan
        for k in range(6):
            if i+k<b.n and not np.isnan(mo[i+k]): return mo[i+k]
        return np.nan
    for pre,(s,e,t0,t1) in {"03:00-07:00 -> 07:00-09:00":("03:00","07:00","07:00","09:00"),"02:00-07:00 -> 07:00-09:00":("02:00","07:00","07:00","09:00"),"03:00-07:00 -> 08:00-09:00":("03:00","07:00","08:00","09:00"),"03:00-07:00 -> 09:00-12:00":("03:00","07:00","09:00","12:00")}.items():
        r=[];d=date(2020,1,1)
        while d<=date(2023,12,31):
            dd=d; d+=timedelta(days=1)
            if dd.weekday()>4: continue
            p0,p1,q0,q1=px(dd,s),px(dd,e),px(dd,t0),px(dd,t1)
            if np.isnan([p0,p1,q0,q1]).any() or p1==p0: continue
            r.append(np.sign(p1-p0)*(q1-q0))
        r=np.array(r); print(f"{pair} {pre}: n={len(r)} mean {r.mean():+.2f} pips hit {(r>0).mean():.3f} t {r.mean()/(r.std(ddof=1)/np.sqrt(len(r))):+.2f}")
