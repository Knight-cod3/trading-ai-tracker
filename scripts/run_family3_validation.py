"""Family 3 v0.1 confirmatory run on VALIDATION (2024-01-01..2025-06-30). Holdout is never loaded."""
import sys, glob, json, hashlib, os
import numpy as np, pandas as pd
from datetime import date, timedelta
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import simulate_cell, resolve_entry_idx, local_to_utc_minute, PIP, DISCARD
from forex_study.panel import _is_open_ny
from forex_study.stats import stationary_bootstrap_indices
lp=f"{ROOT}/preregistration/family3_v0.1_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK HASH MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED: {k}"
print("lock + code verified",flush=True)
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; OUT="/home/claude/results_val_f3"; os.makedirs(OUT,exist_ok=True)
d0,d1=date(2024,1,1),date(2025,6,30); S=40.0; MARK=0.7; SLIP=0.2
HY={"F3a_NY":(7,120),"F3b_MIDMORN":(9,60),"F3c_LONDON":(2,180)}
def trades(b,pair,h,L):
    pip=PIP[pair]; a=b.a; mid_c=(a["bid_c"]+a["ask_c"])/2/pip; mid_o=(a["bid_o"]+a["ask_o"])/2/pip
    ords,nom,dirs=[],[],[]; d=d0
    while d<=d1:
        dd=d; d+=timedelta(days=1)
        u0=local_to_utc_minute(dd,f"{h:02d}:00")
        if u0 is None or not _is_open_ny(u0): continue
        i0=b.index_of(u0); k=L//2
        if i0<0 or i0+L>b.n: continue
        m=i0+k; o=mid_o[i0]; c=mid_c[m-1]            # only bars before the entry bar
        if np.isnan(o) or np.isnan(c) or abs(c-o)<3: continue
        ords.append(dd.toordinal()); nom.append(m); dirs.append(1 if c>o else -1)
    return np.array(ords),np.array(nom),np.array(dirs),L//2-1
def run(pair,h,L):
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="validation")
    ords,nom,dirs,H=trades(b,pair,h,L); idx=resolve_entry_idx(b.a,nom); net=np.full(len(idx),np.nan)
    for dv,nm in ((1,"long"),(-1,"short")):
        s=dirs==dv
        if s.any(): net[s]=simulate_cell(b.a,idx[s],nm,1000.0,S,H,PIP[pair],MARK,slippage_pips=SLIP).net_r["primary"]*S
    ok=~np.isnan(net); return ords[ok],net[ok]
def boot_p(ords,x,B=10000,seed=20261217):
    full=np.arange(ords.min(),ords.max()+1); v=np.zeros(len(full)); w=np.zeros(len(full)); v[ords-ords.min()]=x; w[ords-ords.min()]=1
    rng=np.random.default_rng(seed); idx=stationary_bootstrap_indices(len(full),B,5.0,rng)
    # null: recentre trades to zero mean, resample days (blocks), statistic = mean over trades
    mu=x.mean(); vc=np.where(w>0,v-mu,0.0)
    num=vc[idx].sum(1); den=w[idx].sum(1); stat=num/np.maximum(den,1)
    return float((stat>=mu).mean())
rows=[]
for pair in ["USDJPY","EURUSD","GBPUSD"]:
    for nm,(h,L) in HY.items():
        o,x=run(pair,h,L); p=boot_p(o,x)
        rows.append(dict(pair=pair,hyp=nm,primary=(pair=="USDJPY"),n=len(x),mean_net_pips=x.mean(),se=x.std(ddof=1)/np.sqrt(len(x)),win_rate=(x>0).mean(),p_one_sided=p))
        print(rows[-1],flush=True)
df=pd.DataFrame(rows); df["pass"]=df.primary&(df.n>=150)&(df.mean_net_pips>0)&(df.p_one_sided<0.05/3)
df.to_csv(f"{OUT}/family3_validation.csv",index=False)
print("\nPRIMARY (USDJPY, alpha 0.0167):"); print(df[df.primary].round(4).to_string(index=False))
print("\nCONTROLS (reporting only):"); print(df[~df.primary].round(4).to_string(index=False))
print("PASSES:",int(df["pass"].sum()))
