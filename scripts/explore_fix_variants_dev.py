"""EXPLORATORY (development 2020-2023 only): variants of the 4pm-London-fix reversal (model C)."""
import sys, glob, numpy as np, pandas as pd; sys.path.insert(0,'.')
from datetime import date, timedelta
from forex_study.bars import load_pair
from forex_study.sim import PIP
from forex_study.panel import _is_open_ny
from forex_study import models10 as M
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; R=[]
for p in ("EURUSD","GBPUSD","USDJPY"):
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="development"); a=b.a; pip=PIP[p]
    mo=(a["bid_o"]+a["ask_o"])/2/pip; d=date(2020,1,1)
    while d<=date(2023,12,31):
        u=M.london_fix_utc(d)
        if u.weekday()<5 and _is_open_ny(u):
            i=b.index_of(u)
            if i>=3000 and i+121<b.n:
                row=dict(pair=p,day=d,dow=d.weekday(),monthend=int((d+timedelta(days=3)).month!=d.month),i=i)
                for lb in (15,30,60): row[f"mv{lb}"]=mo[i]-mo[i-lb]
                for h in (15,30,60,120): row[f"fw{h}"]=mo[i+h]-mo[i]
                R.append(row)
        d+=timedelta(days=1)
X=pd.DataFrame(R).dropna()
def rate(m,mvc,fwc,thr):
    s=X[(X[mvc].abs()>=thr)&(X[fwc].abs()>=1)&m]; 
    return (len(s),round(float((-np.sign(s[mvc])==np.sign(s[fwc])).mean()),3)) if len(s) else (0,np.nan)
all_=pd.Series(True,index=X.index)
print("lookback x horizon (|move|>=3):")
for lb in (15,30,60): print(" lb",lb,{h:rate(all_,f"mv{lb}",f"fw{h}",3) for h in (15,30,60,120)})
print("threshold (lb30,h30):",{t:rate(all_,"mv30","fw30",t) for t in (3,5,6,8,10)})
print("month-end vs other (lb30,h30,thr3):",rate(X.monthend==1,"mv30","fw30",3),rate(X.monthend==0,"mv30","fw30",3))
print("weekday (lb30,h30,thr3):",{d:rate(X.dow==d,"mv30","fw30",3) for d in range(5)})
print("pairs:",{p:rate(X.pair==p,"mv30","fw30",3) for p in X.pair.unique()})
