import sys, glob, warnings, numpy as np, pandas as pd
from datetime import date, timedelta
warnings.filterwarnings("ignore")
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP, local_to_utc_minute
from forex_study.panel import _is_open_ny
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, log_loss
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy")
WIN={"A2L_03-08":("03:00",300),"LONDON_02-05":("02:00",180),"NY_07-09":("07:00",120),"LCLOSE_10-12":("10:00",120)}
rows=[]
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="development"); a=b.a; pip=PIP[pair]; n=b.n
    mo=(a["bid_o"]+a["ask_o"])/2/pip; mc=(a["bid_c"]+a["ask_c"])/2/pip; mh=(a["bid_h"]+a["ask_h"])/2/pip; ml=(a["bid_l"]+a["ask_l"])/2/pip
    def at(i,arr=mo):
        for k in range(6):
            if 0<=i+k<n and not np.isnan(arr[i+k]): return arr[i+k]
        return np.nan
    def rng_(i,L): 
        if i<0 or i+L>n: return np.nan
        h=mh[i:i+L]; l=ml[i:i+L]
        return np.nanmax(h)-np.nanmin(l) if not np.isnan(h).all() else np.nan
    days=[date(2020,1,1)+timedelta(days=k) for k in range(1461)]
    for wn,(s,L) in WIN.items():
        raw=[]
        for d in days:
            u=local_to_utc_minute(d,s)
            if u is None or not _is_open_ny(u): continue
            i=b.index_of(u)
            if i<1500 or i+L>=n: continue
            o=at(i); c=mc[i:i+L]
            if np.isnan(o) or np.isnan(c).mean()>0.2: continue
            e=c[~np.isnan(c)][-1]
            ncl=at(i-int(0)); 
            raw.append(dict(d=d,i=i,o=o,net=e-o,rng=rng_(i,L)))
        R=pd.DataFrame(raw)
        R["scale"]=R.rng.shift(1).rolling(20,min_periods=10).mean()
        for r in R.itertuples():
            if np.isnan(r.scale) or np.isnan(r.rng): continue
            i=r.i; o=r.o; sc=r.scale
            p2=at(i-120); p6=at(i-360); p24=at(i-1440); p48=at(i-2880)
            r1=rng_(i-60,60); r6=rng_(i-360,360); r24=rng_(i-1440,1440)
            hi5=np.nanmax(mh[max(0,i-7200):i]); lo5=np.nanmin(ml[max(0,i-7200):i]); m20=np.nanmean(mc[max(0,i-28800):i:60])
            nw=int(np.searchsorted(EV,b.t0+i)<len(EV) and EV[min(np.searchsorted(EV,b.t0+i),len(EV)-1)]<=b.t0+i+L)
            nb=int(np.any((EV>=b.t0+i-360)&(EV<b.t0+i)))
            lvl=(o%50)/50; rd=min(lvl,1-lvl)
            rows.append(dict(pair=pair,win=wn,d=r.d,year=r.d.year,net=r.net/sc,rng=r.rng/sc,netp=r.net,
                f_ret2=(o-p2)/sc,f_ret6=(o-p6)/sc,f_ret24=(o-p24)/sc,f_ret48=(o-p48)/sc,f_r1=r1/sc,f_r6=r6/sc,f_r24=r24/sc,
                f_pos5=(o-lo5)/max(hi5-lo5,1e-9),f_dev20=(o-m20)/sc,f_news_in=nw,f_news_prior=nb,f_round=rd,
                f_mon=int(r.d.weekday()==0),f_tue=int(r.d.weekday()==1),f_wed=int(r.d.weekday()==2),f_thu=int(r.d.weekday()==3)))
    print(pair,"features built",flush=True)
D=pd.DataFrame(rows).dropna(); D.to_csv("/home/claude/explore/prob_features_dev.csv",index=False)
F=[c for c in D.columns if c.startswith("f_")]
out=[]
for wn in WIN:
    X=D[D.win==wn]
    for ytest in (2022,2023):
        tr=X[X.year<ytest]; te=X[X.year==ytest]
        ytr=(tr.net>0).astype(int); yte=(te.net>0).astype(int)
        sc=StandardScaler().fit(tr[F]); 
        lr=LogisticRegression(C=0.05,max_iter=500).fit(sc.transform(tr[F]),ytr); p1=lr.predict_proba(sc.transform(te[F]))[:,1]
        gb=HistGradientBoostingClassifier(max_depth=3,learning_rate=0.05,max_iter=120,min_samples_leaf=60,l2_regularization=1.0).fit(tr[F],ytr); p2=gb.predict_proba(te[F])[:,1]
        base=np.full(len(te),ytr.mean())
        # volatility forecast skill
        from scipy.stats import spearmanr
        vol=HistGradientBoostingClassifier(max_depth=3,learning_rate=0.05,max_iter=120,min_samples_leaf=60).fit(tr[F],(tr.rng>tr.rng.median()).astype(int)); pv=vol.predict_proba(te[F])[:,1]
        out.append(dict(win=wn,test_year=ytest,n_test=len(te),base_up=ytr.mean(),acc_logit=((p1>0.5)==yte).mean(),auc_logit=roc_auc_score(yte,p1),ll_logit_vs_base=log_loss(yte,p1)-log_loss(yte,base),
            acc_gb=((p2>0.5)==yte).mean(),auc_gb=roc_auc_score(yte,p2),ll_gb_vs_base=log_loss(yte,p2)-log_loss(yte,base),
            vol_auc=roc_auc_score((te.rng>tr.rng.median()).astype(int),pv),ret_dir_acc_naive_up=(yte).mean()))
O=pd.DataFrame(out).round(3); pd.set_option("display.width",250); print(O.to_string(index=False)); O.to_csv("/home/claude/explore/prob_model_dev.csv",index=False)
# base-rate outcome table (pips) on development
T=[]
for (pair,wn),X in D.groupby(["pair","win"]):
    for th in (10,20,30,50):
        T.append(dict(pair=pair,window=wn,move_pips=th,P_up=(X.netp>=th).mean(),P_down=(X.netp<=-th).mean(),P_inside=(X.netp.abs()<th).mean()))
T=pd.DataFrame(T).round(3); T.to_csv("/home/claude/explore/outcome_probs_dev.csv",index=False); print(T[T.move_pips.isin([20,30])].to_string(index=False))
