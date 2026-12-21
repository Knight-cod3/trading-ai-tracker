"""Family 9 - key levels, Asian window 'away from nearest level', VALIDATION data, one shot."""
import sys, glob, json, hashlib, os, numpy as np, pandas as pd
from datetime import date, timedelta
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
lp=f"{ROOT}/preregistration/family9_v1.0_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
mk=f"{ROOT}/preregistration/RUN_STARTED_family9.txt"; assert not os.path.exists(mk),"already run"; open(mk,"w").write("started\n"); print("lock verified",flush=True)
from forex_study.bars import load_pair
from forex_study import trend_pullback as tp
from forex_study.sim import PIP, local_to_utc_minute
from forex_study.panel import _is_open_ny
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; MINP=5; L=240
def last_done(b,u): return int(np.searchsorted(b.e.values,u,side="left"))-1
rows=[]
for pair in ("EURUSD","GBPUSD","USDJPY"):
    pip=PIP[pair]; bs=load_pair(pair,sorted(glob.glob(D+f"*{pair.lower()}_1m_20*.csv")),stage="validation"); a=bs.a
    B=tp.bars_tf(a,bs.t0,("1D","4h")); sh,sl=tp.fractals(B["4h"].h.values,B["4h"].l.values)
    d1h,d1l=B["1D"].h.values,B["1D"].l.values; h4h,h4l=B["4h"].h.values,B["4h"].l.values
    mo=(a["bid_o"]+a["ask_o"])/2; mc=(a["bid_c"]+a["ask_c"])/2; d=date(2024,1,1)
    while d<=date(2025,6,30):
        u=local_to_utc_minute(d,"20:00")
        if u is not None and _is_open_ny(u):
            i=bs.index_of(u)
            if i>=3000 and i+L<bs.n and not np.isnan(mo[i]) and not np.isnan(mc[i+L-1]):
                p0=mo[i]; net=(mc[i+L-1]-p0)/pip
                if abs(net)>=MINP:
                    r=dict(pair=pair,day=d,y=1 if net>0 else -1)
                    j=last_done(B["1D"],i)
                    levs={}
                    if j>=1: levs["D1"]=(d1h[j],d1l[j])
                    k=last_done(B["4h"],i); ih=np.flatnonzero(sh[:k]); il=np.flatnonzero(sl[:k])
                    if k>=30 and len(ih) and len(il): levs["H4"]=(h4h[ih[-1]],h4l[il[-1]])
                    for nm,(H,Lw) in levs.items():
                        up=H-p0 if H>p0 else np.inf; dn=p0-Lw if Lw<p0 else np.inf
                        if np.isfinite(up) and np.isfinite(dn):
                            r[nm+"_pred"]=-1 if up<dn else 1; r[nm+"_dist"]=min(up,dn)/pip
                    rows.append(r)
        d+=timedelta(days=1)
df=pd.DataFrame(rows); df["year"]=pd.to_datetime(df.day).dt.year; rng=np.random.default_rng(20261219); out=[]
for nm in ("D1","H4"):
    x=df[df[nm+"_pred"].notna()].copy(); x["hit"]=(x[nm+"_pred"]==x.y).astype(float)
    dm=x.groupby("day").hit.mean().values; B_=10000; n=len(dm)
    bs_=np.array([dm[rng.integers(0,n,n)].mean() for _ in range(B_)]); p=(bs_<=0.5).mean()      # one-sided: hit rate > 0.5
    pp={q:x[x.pair==q].hit.mean() for q in x.pair.unique()}
    res=dict(level=nm,n=len(x),days=n,hit=x.hit.mean(),p_cluster=p,pairs=pp,above50_pairs=sum(v>0.5 for v in pp.values()),
             by_year=x.groupby("year").hit.mean().round(3).to_dict(),
             passed=bool(len(x)>=300 and p<0.025 and sum(v>0.5 for v in pp.values())>=2))
    x["q"]=pd.qcut(x[nm+"_dist"],4,duplicates="drop"); res["by_dist_quartile"]={str(k):round(v,3) for k,v in x.groupby("q").hit.mean().items()}
    out.append(res); print(json.dumps(res,indent=1,default=str))
json.dump(out,open(f"{ROOT}/results/family9_results.json","w"),indent=1,default=str); df.to_csv(f"{ROOT}/results/family9_windows.csv",index=False)
