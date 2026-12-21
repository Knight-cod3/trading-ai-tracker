import numpy as np, pandas as pd, warnings
warnings.filterwarnings("ignore")
from sklearn.ensemble import HistGradientBoostingClassifier
D=pd.read_csv("/home/claude/explore/prob_features_dev.csv"); F=[c for c in D.columns if c.startswith("f_")]
res=[]
for wn,X in D.groupby("win"):
    parts=[]
    for yt in (2022,2023):
        tr=X[X.year<yt]; te=X[X.year==yt].copy()
        m=HistGradientBoostingClassifier(max_depth=3,learning_rate=0.05,max_iter=120,min_samples_leaf=60).fit(tr[F],(tr.rng>tr.rng.median()).astype(int))
        te["pv"]=m.predict_proba(te[F])[:,1]; parts.append(te)
    T=pd.concat(parts); T["tier"]=pd.qcut(T.pv.rank(method="first"),3,labels=["quiet_forecast","normal_forecast","big_forecast"])
    for (pair,tier),S in T.groupby(["pair","tier"],observed=True):
        for th in (20,30):
            res.append(dict(window=wn,pair=pair,forecast=tier,n=len(S),move=th,P_up=(S.netp>=th).mean(),P_down=(S.netp<=-th).mean(),P_inside=(S.netp.abs()<th).mean(),median_range=S.netp.abs().median()))
R=pd.DataFrame(res).round(2); R.to_csv("/home/claude/explore/outcome_by_forecast_2022_23.csv",index=False)
pd.set_option("display.width",200)
for w in ("LONDON_02-05","NY_07-09"):
    print("\n",w); print(R[(R.window==w)&(R.move==20)].drop(columns=["window","move"]).to_string(index=False))
