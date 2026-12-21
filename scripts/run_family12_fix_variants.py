"""Family 12 - 4pm London fix reversal variants, confirmation on 2024-01-01..2026-12-11. One shot."""
import sys, glob, json, hashlib, os, numpy as np, pandas as pd
from datetime import date, timedelta
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
lp=f"{ROOT}/preregistration/family12_v1.0_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
mk=f"{ROOT}/preregistration/RUN_STARTED_family12.txt"; assert not os.path.exists(mk),"already run"; open(mk,"w").write("started\n"); print("lock verified",flush=True)
from forex_study.bars import load_pair
from forex_study.sim import PIP
from forex_study.panel import _is_open_ny
from forex_study import models10 as M
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; V={"V1_lb15_h15":(15,15),"V2_lb15_h30":(15,30)}; R=[]
for p in ("EURUSD","GBPUSD","USDJPY"):
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True); pip=PIP[p]; mo=(b.a["bid_o"]+b.a["ask_o"])/2/pip; d=date(2024,1,1)
    while d<=date(2026,12,11):
        u=M.london_fix_utc(d)
        if u.weekday()<5 and _is_open_ny(u):
            i=b.index_of(u)
            if i>=3000 and i+31<b.n:
                for v,(lb,h) in V.items():
                    x0,x1,x2=mo[i-lb],mo[i],mo[i+h]
                    if not np.isnan([x0,x1,x2]).any() and abs(x1-x0)>=3 and abs(x2-x1)>=1: R.append(dict(v=v,pair=p,day=d,year=d.year,hit=float(-np.sign(x1-x0)==np.sign(x2-x1))))
        d+=timedelta(days=1)
X=pd.DataFrame(R); X.to_csv(f"{ROOT}/results/family12_events.csv",index=False); rng=np.random.default_rng(20261219); out=[]
for v in V:
    x=X[X.v==v]; dm=x.groupby("day").hit.mean().values; n=len(dm); bs=np.array([dm[rng.integers(0,n,n)].mean() for _ in range(10000)]); p=float((bs<=0.5).mean())
    pp=x.groupby("pair").hit.mean().round(4).to_dict(); yr=x.groupby("year").hit.mean().round(3).to_dict()
    res=dict(variant=v,n=len(x),hit=round(x.hit.mean(),4),p_cluster=p,by_pair=pp,by_year=yr,passed=bool(len(x)>=300 and p<0.025 and sum(q>0.5 for q in pp.values())>=2 and sum(q>0.5 for q in yr.values())>=2)); out.append(res); print(json.dumps(res,default=str),flush=True)
json.dump(out,open(f"{ROOT}/results/family12_results.json","w"),indent=1,default=str)
