"""EXPLORATORY (development only): direction predictors restricted to days the frozen model calls 'big' for the window."""
import sys, glob, pickle, warnings, numpy as np, pandas as pd
from datetime import date
warnings.filterwarnings("ignore"); sys.path.insert(0,'.')
from forex_study.bars import load_pair
from forex_study.forecast import *
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
EV=np.load("calendar/events_tier1_epoch_min.npy"); art=pickle.load(open("models/forecast_v1.pkl","rb")); F=art["features"]
X=[]
for p in PAIRS:
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="development")
    X.append(build_features(b,p,EV,date(2020,1,1),date(2023,12,31)))
X=pd.concat(X,ignore_index=True)
X["tier"]="normal"
for wn,w in art["windows"].items():
    m=X.win==wn; pv=w["model"].predict_proba(X.loc[m,F])[:,1]
    X.loc[m,"pv"]=pv; X.loc[m,"tier"]=np.where(pv<=w["q_quiet"],"quiet",np.where(pv>=w["q_big"],"big","normal"))
X=X[X.netp.abs()>=5]; X["y"]=np.sign(X.netp)
print(X.groupby("tier").size().to_dict())
res=[]
for tier in ("big","all"):
    d=X[X.tier=="big"] if tier=="big" else X
    for wn in list(d.win.unique())+["ALL"]:
        dd=d if wn=="ALL" else d[d.win==wn]
        for f in ("f_ret2","f_ret6","f_ret24","f_ret48","f_dev20"):
            s=np.sign(dd[f]); ok=s.notna()&(s!=0); n=int(ok.sum())
            if n<150: continue
            for rule,sg in (("continue",1),("fade",-1)):
                acc=((s[ok]*sg)==dd.y[ok]).mean(); res.append(dict(tier=tier,win=wn,feat=f,rule=rule,n=n,acc=acc,z=(acc-.5)/np.sqrt(.25/n)))
        # position in 5-day range: pos5>0.8 / <0.2
        for rule,sg in (("high_pos_continue_up",1),("high_pos_fade_down",-1)):
            m=dd.f_pos5>0.8; n=int(m.sum())
            if n>=150: res.append(dict(tier=tier,win=wn,feat="f_pos5>.8",rule=rule,n=n,acc=(dd.y[m]==sg).mean(),z=((dd.y[m]==sg).mean()-.5)/np.sqrt(.25/n)))
        for rule,sg in (("low_pos_continue_down",-1),("low_pos_fade_up",1)):
            m=dd.f_pos5<0.2; n=int(m.sum())
            if n>=150: res.append(dict(tier=tier,win=wn,feat="f_pos5<.2",rule=rule,n=n,acc=(dd.y[m]==sg).mean(),z=((dd.y[m]==sg).mean()-.5)/np.sqrt(.25/n)))
R=pd.DataFrame(res); R.to_csv("results/big_day_direction_dev_scan.csv",index=False); pd.set_option("display.width",200)
print("tests",len(R)); print(R[R.tier=="big"].sort_values("z").round(3).iloc[[0,1,2,3,-4,-3,-2,-1]].to_string())
print("big-tier |z|>2.5:"); print(R[(R.tier=="big")&(R.z.abs()>2.5)].round(3).to_string())
print("big-day base rate up:",round((X[X.tier=='big'].y>0).mean(),3),"n",(X.tier=='big').sum())
