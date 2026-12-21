"""Family 11 - six models from the user's documents, M15, direction only. FULL SAMPLE, one shot."""
import sys, glob, json, hashlib, os, numpy as np, pandas as pd
from datetime import date
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
lp=f"{ROOT}/preregistration/family11_v1.0_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
mk=f"{ROOT}/preregistration/RUN_STARTED_family11.txt"; assert not os.path.exists(mk),"already run"; open(mk,"w").write("started\n"); print("lock verified",flush=True)
from forex_study.bars import load_pair
from forex_study.family11 import build
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy"); T=[]
for p in ("EURUSD","GBPUSD","USDJPY"):
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True); T.append(build(b,p,EV,date(2020,1,1),date(2026,12,11)))
X=pd.concat(T,ignore_index=True); X["hit"]=(X.pred==X.y).astype(float); X["year"]=pd.to_datetime(X.day).dt.year; X.to_csv(f"{ROOT}/results/family11_events.csv",index=False)
rng=np.random.default_rng(20261219); ALPHA=0.05/6; out=[]
for m in ("M1","M2","M3","M4","M5","M6"):
    x=X[X.model==m]; dm=x.groupby("day").hit.mean().values; n=len(dm)
    bs=np.array([dm[rng.integers(0,n,n)].mean() for _ in range(10000)]); p=float((bs<=0.5).mean())
    pp=x.groupby("pair").hit.mean().round(4).to_dict(); yr=x.groupby("year").hit.mean().round(3).to_dict()
    pairs_ok=sum(v>0.5 for v in pp.values())>=2; fy=[y for y in yr if y<=2025]; years_ok=sum(yr[y]>0.5 for y in fy)>=0.6*len(fy)
    res=dict(model=m,n=len(x),days=n,hit=round(x.hit.mean(),4),p_cluster=p,by_pair=pp,by_year=yr,passed=bool(len(x)>=300 and p<ALPHA and pairs_ok and years_ok)); out.append(res); print(json.dumps(res,default=str),flush=True)
json.dump(out,open(f"{ROOT}/results/family11_results.json","w"),indent=1,default=str)
