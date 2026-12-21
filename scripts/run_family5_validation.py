import sys, glob, json, hashlib, numpy as np, pandas as pd
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP
lp=f"{ROOT}/preregistration/family5_v0.1_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
print("lock verified",flush=True)
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; V0="2024-01-01"; ALPHA=0.05/6
def boot_p(x,day,B=10000,seed=20261219):
    x=np.asarray(x,float); mu=x.mean(); u,inv=np.unique(day,return_inverse=True)
    s=np.bincount(inv,weights=x-mu); c=np.bincount(inv).astype(float); rng=np.random.default_rng(seed)
    ix=rng.integers(0,len(u),(B,len(u))); return float((s[ix].sum(1)/c[ix].sum(1)>=mu).mean())
rows=[]; yr=[]
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="validation"); a=b.a; pip=PIP[pair]; n=b.n
    mc=(a["bid_c"]+a["ask_c"])/2/pip; mh=(a["bid_h"]+a["ask_h"])/2/pip; ml=(a["bid_l"]+a["ask_l"])/2/pip; sp=float(np.nanmedian((a["ask_c"]-a["bid_c"])/pip))
    valid=~np.isnan(mc); vi=np.flatnonzero(valid); seg=np.full(n,-1); seg[vi]=np.concatenate([[0],np.cumsum(np.diff(vi)>30)])
    idx=np.maximum.accumulate(np.where(valid,np.arange(n),0)); f=mc[idx]; fh=np.where(valid,mh,f); fl=np.where(valid,ml,f); segf=seg[idx]
    last=np.maximum.accumulate(np.where(valid,np.arange(n),-10**9)); segf=np.where((np.arange(n)-last)>30,-1,segf)
    day=np.asarray(pd.to_datetime((b.t0+np.arange(n))*60,unit="s",utc=True).tz_convert("America/New_York").date.astype(str))
    ar=np.arange(n); base=(segf>=0)&(ar>=130)&(ar<n-200)
    PH=pd.Series(fh).shift(1).rolling(60,min_periods=50).max().values; PL=pd.Series(fl).shift(1).rolling(60,min_periods=50).min().values
    ev=[]
    for side in (1,-1):
        m=base&((f>PH) if side==1 else (f<PL)); li=-99
        for k in np.flatnonzero(m):
            if k-li<10: continue
            li=k; ev.append((k,side,(f[k]-PH[k]) if side==1 else (PL[k]-f[k]),PH[k]-PL[k]))
    E=pd.DataFrame(ev,columns=["k","side","dist","rng"]); E["day"]=day[E.k.values]; E=E[segf[E.k.values+60]==segf[E.k.values]]
    E["gain"]=-E.side.values*(f[E.k.values+60]-f[E.k.values])
    dev=E[E.day<V0]; val=E[E.day>=V0]; hv=dev.rng.quantile(2/3)
    for nm,m in (("R1",val.dist>=1.5),("R3",(val.dist>=1.5)&(val.rng>=hv))):
        s=val[m]; days=len(np.unique(day[(ar>=0)&(day>=V0)]))
        rows.append(dict(pair=pair,rule=nm,n=len(s),mean_gain_pips=s.gain.mean(),p_one_sided=boot_p(s.gain.values,s.day.values),median_spread=sp,net_of_median_spread=s.gain.mean()-sp,events_per_day=len(s)/days))
        for y,g in s.groupby(s.day.str[:4]).gain: yr.append(dict(pair=pair,rule=nm,year=y,n=len(g),mean=g.mean()))
    print(pair,"done",flush=True)
r=pd.DataFrame(rows); r["pass"]=(r.n>=200)&(r.mean_gain_pips>0)&(r.p_one_sided<ALPHA); r.to_csv("/home/claude/results_val_f5.csv",index=False); pd.DataFrame(yr).to_csv("/home/claude/results_val_f5_by_year.csv",index=False)
pd.set_option("display.width",200); print(r.round(4).to_string(index=False)); print("alpha",round(ALPHA,5),"PASSES",int(r["pass"].sum())); print(pd.DataFrame(yr).round(3).to_string(index=False))
