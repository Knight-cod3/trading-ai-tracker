import sys, os, glob, json, pickle, hashlib, warnings, numpy as np, pandas as pd
from datetime import date
warnings.filterwarnings("ignore")
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
lp=f"{ROOT}/preregistration/family7_v1.0_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
assert hashlib.sha256(open(f"{ROOT}/models/forecast_v1.pkl","rb").read()).hexdigest()==pre["model_sha256"],"MODEL CHANGED"
MARK=f"{ROOT}/preregistration/HOLDOUT_OPENED_family7.txt"
if os.path.exists(MARK): sys.exit("REFUSED: holdout already opened for Family 7")
open(MARK,"w").write("opened for Family 7 one-shot confirmation\n"); print("lock, code and model verified; holdout opened ONCE",flush=True)
from forex_study.bars import load_pair
from forex_study.forecast import *
from sklearn.metrics import roc_auc_score
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy"); art=pickle.load(open(f"{ROOT}/models/forecast_v1.pkl","rb")); F=art["features"]
parts=[]
for p in PAIRS:
    b=load_pair(p,sorted(glob.glob(DATA+f"*{p.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True)
    last=pd.to_datetime((b.t0+b.n-1)*60,unit="s",utc=True).tz_convert("America/New_York").date()
    parts.append(build_features(b,p,EV,date(2025,5,15),last)); print(p,"features, data through",last,flush=True)
D=pd.concat(parts).dropna(subset=["rng","net"]); D=D[D.d>=date(2025,7,1)].copy(); D["dstr"]=D.d.astype(str)
def boot(fun,days,B,seed):
    u,inv=np.unique(days,return_inverse=True); rng=np.random.default_rng(seed); groups=[np.flatnonzero(inv==g) for g in range(len(u))]; out=np.empty(B)
    for t in range(B): out[t]=fun(np.concatenate([groups[g] for g in rng.integers(0,len(u),len(u))]))
    return out
T1=[];T2=[];cal=[]
for wn in WIN:
    X=D[D.win==wn].copy(); w=art["windows"][wn]; X["pv"]=w["model"].predict_proba(X[F])[:,1]
    X["tier"]=np.where(X.pv<=w["q_quiet"],"quiet",np.where(X.pv>=w["q_big"],"big","normal")); y=(X.rng>w["median_scaled_range"]).astype(int).values
    auc=roc_auc_score(y,X.pv); bs=boot(lambda ix:roc_auc_score(y[ix],X.pv.values[ix]),X.dstr.values,2000,20261222); p=float((bs<=0.5).mean())
    T1.append(dict(win=wn,n=len(X),first=str(X.d.min()),last=str(X.d.max()),auc=auc,p_one_sided=p,**{"pass":bool(auc>=0.58 and p<0.0125)}))
    big=(X.netp.abs()>=20).astype(float).values; tb=(X.tier=="big").values; tq=(X.tier=="quiet").values
    diff=lambda ix:big[ix][tb[ix]].mean()-big[ix][tq[ix]].mean(); d0=diff(np.arange(len(X))); bd=boot(diff,X.dstr.values,2000,20261223)-d0
    p2=float((bd>=d0).mean()); T2.append(dict(win=wn,P_big_tier=big[tb].mean(),P_quiet_tier=big[tq].mean(),diff=d0,p_one_sided=p2,**{"pass":bool(d0>0 and p2<0.0125)}))
    for (pair,tier),S in X.groupby(["pair","tier"]):
        f=art["odds"][(art["odds"].win==wn)&(art["odds"].pair==pair)&(art["odds"].tier==tier)].iloc[0]
        cal.append(dict(win=wn,pair=pair,tier=tier,n=len(S),up20=(S.netp>=20).mean(),frozen_up20=f.P_up20,down20=(S.netp<=-20).mean(),frozen_down20=f.P_down20,inside=(S.netp.abs()<20).mean(),frozen_inside=f.P_inside20))
T1=pd.DataFrame(T1);T2=pd.DataFrame(T2);C=pd.DataFrame(cal); C["abs_err_inside"]=(C.inside-C.frozen_inside).abs()
T1.to_csv("/home/claude/results_hold_f7_T1.csv",index=False);T2.to_csv("/home/claude/results_hold_f7_T2.csv",index=False);C.to_csv("/home/claude/results_hold_f7_calibration.csv",index=False)
pd.set_option("display.width",220); print("\nT1 AUC (alpha .0125)\n",T1.round(4).to_string(index=False)); print("\nT2 big minus quiet tier P(|net|>=20)\n",T2.round(4).to_string(index=False))
print("\nCalibration vs frozen odds (reporting)\n",C.round(2).to_string(index=False)); print("\nmean abs error on P(inside) (weighted by n):",round(float((C.abs_err_inside*C.n).sum()/C.n.sum()),3))
