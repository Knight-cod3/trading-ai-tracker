"""Freeze the move-size forecast: train on data <= 2025-06-30 ONLY; thresholds and odds table from expanding walk-forward out-of-sample predictions."""
import sys, glob, pickle, hashlib, warnings, numpy as np, pandas as pd
from datetime import date
warnings.filterwarnings("ignore")
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.forecast import *
from sklearn.ensemble import HistGradientBoostingClassifier
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy")
parts=[]
for p in PAIRS:
    b=load_pair(p,sorted(glob.glob(DATA+f"*{p.lower()}_1m_20*.csv")),stage="validation")
    parts.append(build_features(b,p,EV,date(2020,1,1),date(2025,6,30))); print(p,"features",flush=True)
D=pd.concat(parts).dropna(subset=["rng","net"]); F=feature_cols(D)
art={"version":"forecast_v1","trained_through":"2025-06-30","features":F,"windows":{}}; odds=[]
for wn in WIN:
    X=D[D.win==wn]; med=X.rng.median(); oof=[]
    for yt in (2022,2023,2024,2025):
        tr=X[X.year<yt]; te=X[X.year==yt].copy()
        m=HistGradientBoostingClassifier(**MODEL_KW).fit(tr[F],(tr.rng>tr.rng.median()).astype(int)); te["pv"]=m.predict_proba(te[F])[:,1]; oof.append(te)
    O=pd.concat(oof); q1,q2=np.quantile(O.pv,[1/3,2/3]); O["tier"]=np.where(O.pv<=q1,"quiet",np.where(O.pv>=q2,"big","normal"))
    final=HistGradientBoostingClassifier(**MODEL_KW).fit(X[F],(X.rng>med).astype(int))
    art["windows"][wn]=dict(model=final,median_scaled_range=float(med),q_quiet=float(q1),q_big=float(q2))
    for (pair,tier),S in O.groupby(["pair","tier"]):
        odds.append(dict(win=wn,pair=pair,tier=tier,n=len(S),P_up20=(S.netp>=20).mean(),P_down20=(S.netp<=-20).mean(),P_inside20=(S.netp.abs()<20).mean(),P_abs30=(S.netp.abs()>=30).mean(),median_abs_net=S.netp.abs().median(),median_range=S.rngp.median()))
art["odds"]=pd.DataFrame(odds)
pickle.dump(art,open(ROOT+"/models/forecast_v1.pkl","wb")); art["odds"].round(3).to_csv(ROOT+"/models/forecast_v1_odds_table.csv",index=False)
h=hashlib.sha256(open(ROOT+"/models/forecast_v1.pkl","rb").read()).hexdigest(); open(ROOT+"/models/forecast_v1.sha256","w").write(h+"  forecast_v1.pkl\n"); print("model sha256",h)
print(art["odds"].round(2).to_string(index=False))
