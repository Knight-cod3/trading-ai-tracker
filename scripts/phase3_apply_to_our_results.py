"""Apply Phase 3 tools to what we already found (analysis of existing results, no new confirmatory claim)."""
import sys, glob, json, pickle, warnings, numpy as np, pandas as pd
from datetime import date
warnings.filterwarnings("ignore"); ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_phase3 import *
from forex_phase3.gauntlet import to_registry_evidence
out={}
# (a) PBO across the 11 Family 10/11 trial series, by quarter
E10=pd.read_csv(f"{ROOT}/results/family10_events.csv"); E11=pd.read_csv(f"{ROOT}/results/family11_events.csv"); E=pd.concat([E10[["model","day","hit"]],E11[["model","day","hit"]]])
E["q"]=pd.to_datetime(E.day).dt.to_period("Q").astype(str); M=E.groupby(["q","model"]).hit.mean().unstack()-0.5; M=M.dropna(axis=1,thresh=20)
M=M.fillna(0.0); r=pbo_cscv(M.values,n_splits=8); out["pbo_f10_f11"]=dict(trials=list(M.columns),quarters=len(M),**r); print("PBO across",list(M.columns),r)
# (b) gauntlet for the two ideas that passed
p_all=[json.load(open(f"{ROOT}/results/family10_results.json")),json.load(open(f"{ROOT}/results/family11_results.json"))]; P=[x["p_cluster"] for L in p_all for x in L]
G={}
for name,df in (("fix_reversal_C",E10[E10.model=="C"]),("zone_return_M1",E11[E11.model=="M1"])):
    rep=evaluate_hypothesis(df[["day","hit"]],n_trials=11,oos_start="2024-01-01",pbo=r["pbo"],all_p=P); G[name]=rep
    print("\n",name,rep["verdict"],"->",rep["recommended_status"]); [print("   ",("PASS" if g["passed"] else "FAIL"),g["gate"],"|",g["detail"]) for g in rep["gates"]]
out["gauntlet"]=G
# (c) calibration + walk-forward stability of the move-size forecast
from forex_study.bars import load_pair
from forex_study.forecast import *
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy"); art=pickle.load(open(f"{ROOT}/models/forecast_v1.pkl","rb")); F=art["features"]
parts=[]
for p in PAIRS:
    b=load_pair(p,sorted(glob.glob(DATA+f"*{p.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True); parts.append(build_features(b,p,EV,date(2020,1,1),date(2026,12,11)))
D=pd.concat(parts).dropna(subset=["rng","net"]); D["date"]=pd.to_datetime(D.d)
cal=[]; wf=[]
for wn in WIN:
    X=D[(D.win==wn)&(D.date>="2025-07-01")]; w=art["windows"][wn]; pv=w["model"].predict_proba(X[F])[:,1]; y=(X.rng>w["median_scaled_range"]).astype(float).values
    bd=brier_decomposition(pv,y); cal.append(dict(window=wn,n=len(X),auc=roc_auc_score(y,pv),ece=ece(pv,y),mean_stated=pv.mean(),realised_big_rate=y.mean(),**bd))
    Xw=D[D.win==wn].sort_values("date").reset_index(drop=True)
    T,s=run_walk_forward(Xw,"date",lambda a,b:HistGradientBoostingClassifier(**MODEL_KW).fit(a[F],(a.rng>a.rng.median()).astype(int)).predict_proba(b[F])[:,1],
                         lambda b,pr:roc_auc_score((b.rng>Xw.rng.median()).astype(int),pr),min_train_periods=2,embargo_days=3)
    T["window"]=wn; wf.append(T); print(wn,"walk-forward AUC by year",dict(zip(T.fold,T.metric.round(3))),"mean",round(s["mean"],3),"worst",round(s["worst"],3))
CAL=pd.DataFrame(cal); WF=pd.concat(wf); CAL.to_csv(f"{ROOT}/results/phase3_forecast_calibration_holdout.csv",index=False); WF.to_csv(f"{ROOT}/results/phase3_forecast_walkforward.csv",index=False)
print("\ncalibration on holdout (frozen model):"); print(CAL.round(3).to_string(index=False))
json.dump(out,open(f"{ROOT}/results/phase3_applied.json","w"),indent=1,default=str)
