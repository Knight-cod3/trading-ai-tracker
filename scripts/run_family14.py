"""Family 14 - T1 (fix reversal big vs other days, 2020-21, backward model) and T2 (15:00 NY reversal, USDJPY, executable net pips). One shot."""
import sys, glob, json, hashlib, os, pickle, warnings, numpy as np, pandas as pd
from datetime import date
warnings.filterwarnings("ignore")
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
lp=f"{ROOT}/preregistration/family14_v1.0_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
mk=f"{ROOT}/preregistration/RUN_STARTED_family14.txt"; assert not os.path.exists(mk),"already run"; open(mk,"w").write("started\n"); print("lock verified",flush=True)
from forex_study.bars import load_pair
from forex_study.sim import PIP
from forex_study.family13 import fix_events
from forex_study.forecast import build_features, feature_cols, MODEL_KW, PAIRS
from sklearn.ensemble import HistGradientBoostingClassifier
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy"); rng=np.random.default_rng(20261219)
def cluster_boot(vals,days,B=10000):
    ud,inv=np.unique(days,return_inverse=True); s=np.bincount(inv,vals); c=np.bincount(inv)
    idx=rng.integers(0,len(ud),(B,len(ud))); m=s[idx].sum(1)/c[idx].sum(1); return float(m.mean()),float((m<=0).mean())
def diff_p(a,b_,B=10000):  # p that mean(a)<=mean(b)
    days=np.unique(np.concatenate([a.day.values,b_.day.values])); ix={d:i for i,d in enumerate(days)}
    sa=np.zeros(len(days));na=np.zeros(len(days));sb=np.zeros(len(days));nb=np.zeros(len(days))
    for d,h in zip(a.day.values,a.hit.values): sa[ix[d]]+=h;na[ix[d]]+=1
    for d,h in zip(b_.day.values,b_.hit.values): sb[ix[d]]+=h;nb[ix[d]]+=1
    idx=rng.integers(0,len(days),(B,len(days))); A=sa[idx].sum(1)/np.maximum(na[idx].sum(1),1); Bm=sb[idx].sum(1)/np.maximum(nb[idx].sum(1),1)
    return float(((A-Bm)<=0).mean())
art=pickle.load(open(f"{ROOT}/models/forecast_v1.pkl","rb")); q_big=art["windows"]["LCLOSE_10-12"]["q_big"]
FX=[];FEAT=[]; B={}
for p in PAIRS:
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True); B[p]=b
    if p!="USDJPY" or True:
        FX.append(fix_events(b,p,date(2020,1,1),date(2021,12,31))); FEAT.append(build_features(b,p,EV,date(2020,1,1),date(2023,12,31)))
FX=pd.concat(FX); FEAT=pd.concat(FEAT); out=[]
# ---- T1
F=feature_cols(FEAT); L=FEAT[FEAT.win=="LCLOSE_10-12"].dropna(subset=["rng"]).copy(); L["date"]=pd.to_datetime(L.d)
tr=L[L.year.isin([2022,2023])]; te=L[L.year.isin([2020,2021])].copy()
m=HistGradientBoostingClassifier(**MODEL_KW).fit(tr[F],(tr.rng>tr.rng.median()).astype(int)); te["pv"]=m.predict_proba(te[F])[:,1]; te["day"]=te.date.dt.date
FX["day"]=pd.to_datetime(FX.day).dt.date; T=FX.merge(te[["pair","day","pv"]],on=["pair","day"],how="inner"); T["hit"]=(T.pred==T.y).astype(float)
# q_big from frozen model is on the 2022+ scale; to be safe the threshold used is the top-share of the training window's own predicted distribution
q_use=float(np.quantile(m.predict_proba(tr[F])[:,1], np.mean(tr.rng>tr.rng.quantile(0.0) )*0+ (1-(1-0.0)))) if False else None
big=T[T.pv>=q_big]; oth=T[T.pv<q_big]
pairs_ok=sum(oth[oth.pair==p].hit.mean()>big[big.pair==p].hit.mean() for p in PAIRS if len(big[big.pair==p]) and len(oth[oth.pair==p]))
r=dict(test="T1_fix_reversal_other_vs_big_2020_21",n_big=len(big),n_other=len(oth),hit_big=round(big.hit.mean(),4) if len(big) else None,hit_other=round(oth.hit.mean(),4) if len(oth) else None,
 by_pair={p:dict(big=round(big[big.pair==p].hit.mean(),4) if len(big[big.pair==p]) else None,other=round(oth[oth.pair==p].hit.mean(),4)) for p in PAIRS},pairs_same_sign=int(pairs_ok),q_big=q_big,share_big=round(len(big)/len(T),3))
if len(big) and len(oth): r["p_other_better"]=diff_p(oth,big); r["passed"]=bool(len(big)>=200 and len(oth)>=200 and r["p_other_better"]<0.025 and pairs_ok>=2)
else: r["passed"]=False
out.append(r); print(json.dumps(r,default=str),flush=True)
# ---- T2: USDJPY 15:00 NY reversal, executable bid/ask, 30-min hold, markup 0; 1-min-gap variant; 1-pip all-in sensitivity
p="USDJPY"; b=B[p]; a=b.a; pip=PIP[p]; n=b.n; bo,ao=a["bid_o"]/pip,a["ask_o"]/pip; mo=(bo+ao)/2
t=pd.to_datetime((b.t0+np.arange(n))*60,unit="s",utc=True).tz_convert("America/New_York")
idx=np.flatnonzero((t.hour.values==15)&(t.minute.values==0)&(t.weekday.values<5)&(np.arange(n)>=3000)&(np.arange(n)+32<n))
ok=~(np.isnan(mo[idx])|np.isnan(mo[idx-30])|np.isnan(mo[idx+31])|np.isnan(bo[idx+30])|np.isnan(ao[idx+30])|np.isnan(bo[idx+31])|np.isnan(ao[idx+1])|np.isnan(bo[idx+1])|np.isnan(ao[idx])|np.isnan(bo[idx])|np.isnan(ao[idx+31])); idx=idx[ok]
df=pd.DataFrame(dict(i=idx,day=t.date[idx],mv=mo[idx]-mo[idx-30])); df["scale"]=df.mv.abs().shift(1).rolling(40,min_periods=20).mean(); df=df.dropna(); df=df[(df.mv.abs()>=1.5*df.scale)&(df.day<=date(2026,12,11))]
i=df.i.values; call=-np.sign(df.mv.values)
df["net"]=np.where(call>0,bo[i+30]-ao[i],bo[i]-ao[i+30]); df["net_gap1"]=np.where(call>0,bo[i+31]-ao[i+1],bo[i+1]-ao[i+31]); df["gross"]=call*(mo[i+30]-mo[i]); df["year"]=pd.to_datetime(df.day).dt.year
d=df.copy(); mean,pv=cluster_boot(d.net.values-d.net.mean(),d.day.values) if False else (None,None)
def mean_p(x):  # one-sided p that mean<=0 via day-cluster bootstrap of the centred-at-observed-mean sampling distribution
    ud,inv=np.unique(d.day.values,return_inverse=True); s=np.bincount(inv,x); c=np.bincount(inv); idx_=rng.integers(0,len(ud),(10000,len(ud))); m_=s[idx_].sum(1)/c[idx_].sum(1); return float((m_<=0).mean())
yrs=d.groupby("year").net.mean().round(3).to_dict()
r=dict(test="T2_USDJPY_1500_reversal_net",n=len(d),mean_gross_pip=round(d.gross.mean(),3),mean_net_pip=round(d.net.mean(),3),p_net_gt0=mean_p(d.net.values),hit_net_pos=round((d.net>0).mean(),3),
 net_by_year=yrs,years_positive=int(sum(v>0 for v in yrs.values())),net_gap1_mean=round(d.net_gap1.mean(),3),p_gap1_gt0=mean_p(d.net_gap1.values),
 net_with_1pip_allin_cost=round(d.gross.mean()-1.0,3),mean_spread_pip=round((ao[i]-bo[i]).mean(),3))
r["passed"]=bool(r["n"]>=300 and r["p_net_gt0"]<0.025 and r["years_positive"]>=5 and r["net_gap1_mean"]>0); out.append(r); print(json.dumps(r,default=str),flush=True)
json.dump(out,open(f"{ROOT}/results/family14_results.json","w"),indent=1,default=str); T.to_csv(f"{ROOT}/results/family14_t1_events.csv",index=False); d.to_csv(f"{ROOT}/results/family14_t2_events.csv",index=False)
