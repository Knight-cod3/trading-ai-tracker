"""Family 13 - four queued ideas (I-001..I-004), direction only, zero costs. One shot."""
import sys, glob, json, hashlib, os, pickle, warnings, numpy as np, pandas as pd
from datetime import date
warnings.filterwarnings("ignore")
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
lp=f"{ROOT}/preregistration/family13_v1.0_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
mk=f"{ROOT}/preregistration/RUN_STARTED_family13.txt"; assert not os.path.exists(mk),"already run"; open(mk,"w").write("started\n"); print("lock verified",flush=True)
from forex_study.bars import load_pair
from forex_study.family13 import build_h1, fix_events, zone_events
from forex_study.forecast import build_features, feature_cols, WIN, MODEL_KW, PAIRS
from forex_phase3 import day_cluster_pvalue
from sklearn.ensemble import HistGradientBoostingClassifier
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy"); rng=np.random.default_rng(20261219)
d_all0, d_all1 = date(2020,1,1), date(2026,12,11)
H1=[];FX=[];ZN=[];FEAT=[]
for p in PAIRS:
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True)
    H1.append(build_h1(b,p,d_all0,d_all1)); FX.append(fix_events(b,p,d_all0,d_all1)); ZN.append(zone_events(b,p,EV,d_all0,d_all1)); FEAT.append(build_features(b,p,EV,d_all0,d_all1)); print(p,"built",flush=True)
H1=pd.concat(H1); FX=pd.concat(FX); ZN=pd.concat(ZN); FEAT=pd.concat(FEAT)
for X in (H1,FX,ZN): X["hit"]=(X.pred==X.y).astype(float); X["year"]=pd.to_datetime(X.day).dt.year
def diff_p(a,b_,B=10000):
    days=np.unique(np.concatenate([a.day.values,b_.day.values])); ix={d:i for i,d in enumerate(days)}
    sa=np.zeros(len(days));na=np.zeros(len(days));sb=np.zeros(len(days));nb=np.zeros(len(days))
    for d,h in zip(a.day.values,a.hit.values): sa[ix[d]]+=h;na[ix[d]]+=1
    for d,h in zip(b_.day.values,b_.hit.values): sb[ix[d]]+=h;nb[ix[d]]+=1
    idx=rng.integers(0,len(days),(B,len(days))); A=sa[idx].sum(1)/np.maximum(na[idx].sum(1),1); Bm=sb[idx].sum(1)/np.maximum(nb[idx].sum(1),1)
    return float(((A-Bm)<=0).mean())
def summarize(x,name,alpha,years_range,min_year_share=0.6,min_pairs=2,extra=None):
    p=day_cluster_pvalue(x.hit.values,x.day.values,0.5,10000); pp=x.groupby("pair").hit.mean().round(4).to_dict(); yr=x.groupby("year").hit.mean().round(3).to_dict()
    fy=[y for y in yr if y in years_range]; yok=sum(yr[y]>0.5 for y in fy)>=min_year_share*len(fy) if fy else False
    r=dict(test=name,n=len(x),hit=round(x.hit.mean(),4),p_cluster=p,alpha=alpha,by_pair=pp,by_year=yr,pairs_ok=sum(v>0.5 for v in pp.values())>=min_pairs,years_ok=bool(yok)); r.update(extra or {}); return r
out=[]
# H1 (I-001): hour 15 NY reversal; stricter alpha for having been picked as best of 24 hours
r=summarize(H1,"H1_15NY_reversal",0.0125/24,range(2020,2026)); r["passed"]=bool(r["n"]>=300 and r["p_cluster"]<r["alpha"] and r["pairs_ok"] and r["years_ok"]); out.append(r); print(json.dumps(r,default=str),flush=True)
# H2 (I-002): fix reversal with pre-fix move >= 6 pips, 2024-01-01..
F2=FX[(pd.to_datetime(FX.day)>="2024-01-01")&(FX.mv.abs()>=6)].copy(); F2["hit"]=(F2.pred==F2.y).astype(float); F2["year"]=pd.to_datetime(F2.day).dt.year
r=summarize(F2,"H2_fix_6plus_2024on",0.0125,range(2024,2027),min_year_share=2/3); r["passed"]=bool(r["n"]>=300 and r["p_cluster"]<r["alpha"] and r["pairs_ok"] and r["years_ok"])
F3_=FX[(pd.to_datetime(FX.day)>="2024-01-01")&(FX.mv.abs()<6)].copy(); F3_["hit"]=(F3_.pred==F3_.y).astype(float); r["context_3to6_pips_hit"]=round(F3_.hit.mean(),4); r["context_n_3to6"]=len(F3_); out.append(r); print(json.dumps(r,default=str),flush=True)
# H3 (I-003): fix reversal on forecast-big days; walk-forward forecast of the London-close window (train on years before each test year)
art=pickle.load(open(f"{ROOT}/models/forecast_v1.pkl","rb")); F=feature_cols(FEAT); w=art["windows"]["LCLOSE_10-12"]; q_big=w["q_big"]
L=FEAT[FEAT.win=="LCLOSE_10-12"].dropna(subset=["rng"]).copy(); L["date"]=pd.to_datetime(L.d); L["pv"]=np.nan
for yt in range(2022,2027):
    tr=L[L.year<yt]; te=L.year==yt; m=HistGradientBoostingClassifier(**MODEL_KW).fit(tr[F],(tr.rng>tr.rng.median()).astype(int)); L.loc[te,"pv"]=m.predict_proba(L.loc[te,F])[:,1]
L=L.dropna(subset=["pv"])[["pair","date","pv"]]; L["day"]=L.date.dt.date; F4=FX.copy(); F4["day"]=pd.to_datetime(F4.day).dt.date; F4=F4.merge(L[["pair","day","pv"]],on=["pair","day"],how="inner")
F4["hit"]=(F4.pred==F4.y).astype(float); F4["year"]=pd.to_datetime(F4.day).dt.year; big=F4[F4.pv>=q_big]; oth=F4[F4.pv<q_big]
r=summarize(big,"H3_fix_on_forecast_big_days",0.0125,range(2022,2027),min_year_share=0.6); r["other_days_hit"]=round(oth.hit.mean(),4); r["n_other"]=len(oth); r["p_big_better_than_other"]=diff_p(big,oth)
r["passed"]=bool(r["n"]>=300 and r["p_cluster"]<r["alpha"] and r["pairs_ok"] and r["years_ok"] and r["hit"]>r["other_days_hit"]); out.append(r); print(json.dumps(r,default=str),flush=True)
# H4 (I-004): zone return, larger departure vs 1.5-3 ATR; also fast vs slow (report only)
lg=ZN[ZN.group=="large"]; md=ZN[ZN.group=="mid"]
r=summarize(lg,"H4_zone_large_departure",0.0125,range(2020,2026)); r["mid_hit"]=round(md.hit.mean(),4); r["n_mid"]=len(md); r["p_large_better_than_mid"]=diff_p(lg,md)
r["passed"]=bool(r["n"]>=300 and r["p_cluster"]<r["alpha"] and r["pairs_ok"] and r["years_ok"] and r["hit"]>r["mid_hit"] and r["p_large_better_than_mid"]<0.0125); out.append(r); print(json.dumps(r,default=str),flush=True)
fa=ZN[ZN.group=="fast"]; sl=ZN[ZN.group=="slow"]; print("REPORT ONLY fast vs slow:",dict(fast_n=len(fa),fast_hit=round(fa.hit.mean(),4),slow_n=len(sl),slow_hit=round(sl.hit.mean(),4),p_fast_better=diff_p(fa,sl)),flush=True)
json.dump(out,open(f"{ROOT}/results/family13_results.json","w"),indent=1,default=str)
H1.to_csv(f"{ROOT}/results/family13_h1_events.csv",index=False); F4.to_csv(f"{ROOT}/results/family13_h3_events.csv",index=False); ZN.to_csv(f"{ROOT}/results/family13_h4_events.csv",index=False)
