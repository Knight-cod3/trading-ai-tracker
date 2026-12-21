"""Family 10 - published-evidence models A1,A2,B,C,D, direction only, zero costs. FULL SAMPLE, one shot."""
import sys, glob, json, hashlib, os, numpy as np, pandas as pd
from datetime import date
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
lp=f"{ROOT}/preregistration/family10_v1.0_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
mk=f"{ROOT}/preregistration/RUN_STARTED_family10.txt"; assert not os.path.exists(mk),"already run"; open(mk,"w").write("started\n"); print("lock verified",flush=True)
from forex_study.bars import load_pair
from forex_study.family10 import build
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; T=[]
for p in ("EURUSD","GBPUSD","USDJPY"):
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True); T.append(build(b,p,date(2020,1,1),date(2026,12,11)))
X=pd.concat(T,ignore_index=True); X["hit"]=(X.pred==X.y).astype(float); X["year"]=pd.to_datetime(X.day).dt.year; X.to_csv(f"{ROOT}/results/family10_events.csv",index=False)
rng=np.random.default_rng(20261219); ALPHA=0.01; out=[]
for m in ("A1","A2","B","C","D"):
    x=X[X.model==m]; dm=x.groupby("day").hit.mean().values; n=len(dm)
    bs=np.array([dm[rng.integers(0,n,n)].mean() for _ in range(10000)]); p=float((bs<=0.5).mean())
    pp=x.groupby("pair").hit.mean().round(4).to_dict(); yr=x.groupby("year").hit.mean().round(3).to_dict()
    need_pairs=(len(pp)>=2); pairs_ok=(sum(v>0.5 for v in pp.values())>=(len(pp) if len(pp)==2 else 2)) if need_pairs else True
    full_years=[y for y in yr if y<=2025]; years_ok=sum(yr[y]>0.5 for y in full_years)>=0.6*len(full_years)
    res=dict(model=m,n=len(x),days=n,hit=round(x.hit.mean(),4),p_cluster=p,by_pair=pp,by_year=yr,by_window=x.groupby("win").hit.mean().round(3).to_dict(),
             passed=bool(len(x)>=300 and p<ALPHA and pairs_ok and years_ok)); out.append(res); print(json.dumps(res,default=str),flush=True)
json.dump(out,open(f"{ROOT}/results/family10_results.json","w"),indent=1,default=str)
