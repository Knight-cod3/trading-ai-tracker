import sys, glob, json, hashlib, warnings, numpy as np, pandas as pd
from datetime import date, timedelta
warnings.filterwarnings("ignore")
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP, local_to_utc_minute
from forex_study.panel import _is_open_ny
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
lp=f"{ROOT}/preregistration/family6_v1.0_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
print("lock verified",flush=True)
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy")
WIN={"A2L_03-08":("03:00",300,60),"LONDON_02-05":("02:00",180,45),"NY_07-09":("07:00",120,30),"LCLOSE_10-12":("10:00",120,30)}
rows=[]
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="validation"); a=b.a; pip=PIP[pair]; n=b.n
    mo=(a["bid_o"]+a["ask_o"])/2/pip; mc=(a["bid_c"]+a["ask_c"])/2/pip; mh=(a["bid_h"]+a["ask_h"])/2/pip; ml=(a["bid_l"]+a["ask_l"])/2/pip
    def at(i,arr=mo):
        for k in range(6):
            if 0<=i+k<n and not np.isnan(arr[i+k]): return arr[i+k]
        return np.nan
    def atb(i):
        for k in range(6):
            if 0<=i-k<n and not np.isnan(mc[i-k]): return mc[i-k]
        return np.nan
    def rng_(i,L):
        if i<0 or i+L>n: return np.nan
        h=mh[i:i+L]; l=ml[i:i+L]; return np.nanmax(h)-np.nanmin(l) if not np.isnan(h).all() else np.nan
    days=[date(2020,1,1)+timedelta(days=k) for k in range((date(2025,6,30)-date(2020,1,1)).days+1)]
    for wn,(s,L,cp) in WIN.items():
        raw_=[]
        for d in days:
            u=local_to_utc_minute(d,s)
            if u is None or not _is_open_ny(u): continue
            i=b.index_of(u)
            if i<1500 or i+L>=n: continue
            o=at(i); c=mc[i:i+L]
            if np.isnan(o) or np.isnan(c).mean()>0.2: continue
            e=c[~np.isnan(c)][-1]; raw_.append(dict(d=d,i=i,o=o,net=e-o,rng=rng_(i,L),pcp=atb(i+cp-1)))
        R=pd.DataFrame(raw_); R["scale"]=R.rng.shift(1).rolling(20,min_periods=10).mean()
        for r in R.itertuples():
            if np.isnan(r.scale) or np.isnan(r.rng): continue
            i=r.i; o=r.o; sc=r.scale
            p2,p6,p24,p48=at(i-120),at(i-360),at(i-1440),at(i-2880)
            hi5=np.nanmax(mh[max(0,i-7200):i]); lo5=np.nanmin(ml[max(0,i-7200):i]); m20=np.nanmean(mc[max(0,i-28800):i:60])
            j=np.searchsorted(EV,b.t0+i); nw=int(j<len(EV) and EV[j]<=b.t0+i+L); nb=int(np.any((EV>=b.t0+i-360)&(EV<b.t0+i)))
            lvl=(o%50)/50
            rows.append(dict(pair=pair,win=wn,d=r.d,year=r.d.year,net=r.net/sc,rng=r.rng/sc,netp=r.net,cpp=r.pcp-o,scale=sc,
              f_ret2=(o-p2)/sc,f_ret6=(o-p6)/sc,f_ret24=(o-p24)/sc,f_ret48=(o-p48)/sc,f_r1=rng_(i-60,60)/sc,f_r6=rng_(i-360,360)/sc,f_r24=rng_(i-1440,1440)/sc,
              f_pos5=(o-lo5)/max(hi5-lo5,1e-9),f_dev20=(o-m20)/sc,f_news_in=nw,f_news_prior=nb,f_round=min(lvl,1-lvl),
              f_mon=int(r.d.weekday()==0),f_tue=int(r.d.weekday()==1),f_wed=int(r.d.weekday()==2),f_thu=int(r.d.weekday()==3)))
    print(pair,"features",flush=True)
D=pd.DataFrame(rows).dropna(); D["dstr"]=D.d.astype(str); F=[c for c in D.columns if c.startswith("f_")]
def boot(fun,x,days,B,seed):
    u,inv=np.unique(days,return_inverse=True); rng=np.random.default_rng(seed); out=np.empty(B)
    groups=[np.flatnonzero(inv==g) for g in range(len(u))]
    for t in range(B):
        ix=np.concatenate([groups[g] for g in rng.integers(0,len(u),len(u))]); out[t]=fun(ix)
    return out
resA1=[];resA2=[];resB=[];tiers=[]
for wn,(s,L,cp) in WIN.items():
    X=D[D.win==wn]; dev=X[X.year<=2023]; val=X[X.year>=2024].copy()
    med=dev.rng.median(); kw=dict(max_depth=3,learning_rate=0.05,max_iter=120,min_samples_leaf=60)
    oof=[]
    for yt in (2022,2023):
        tr=dev[dev.year<yt]; te=dev[dev.year==yt]; m=HistGradientBoostingClassifier(**kw).fit(tr[F],(tr.rng>tr.rng.median()).astype(int)); oof.append(m.predict_proba(te[F])[:,1])
    q1,q2=np.quantile(np.concatenate(oof),[1/3,2/3])
    m=HistGradientBoostingClassifier(**kw).fit(dev[F],(dev.rng>med).astype(int)); val["pv"]=m.predict_proba(val[F])[:,1]
    val["tier"]=np.where(val.pv<=q1,"quiet",np.where(val.pv>=q2,"big","normal")); y=(val.rng>med).astype(int).values
    auc=roc_auc_score(y,val.pv); bs=boot(lambda ix:roc_auc_score(y[ix],val.pv.values[ix]),y,val.dstr.values,2000,20261220)
    resA1.append(dict(win=wn,n=len(val),auc=auc,p_one_sided=float((bs<=0.5).mean()),**{"pass":(auc>=0.58)&((bs<=0.5).mean()<0.0125)}))
    big=(val.netp.abs()>=20).astype(float).values; tb=(val.tier=="big").values; tq=(val.tier=="quiet").values
    diff=lambda ix:big[ix][tb[ix]].mean()-big[ix][tq[ix]].mean()
    d0=diff(np.arange(len(val))); bd=boot(diff,big,val.dstr.values,2000,20261221); bd=bd-d0
    resA2.append(dict(win=wn,P_big_tier=big[tb].mean(),P_quiet_tier=big[tq].mean(),diff=d0,p_one_sided=float((bd>=d0).mean()),**{"pass":(d0>0)&((bd>=d0).mean()<0.0125)}))
    for (pair,tier),S in val.groupby(["pair","tier"]): tiers.append(dict(win=wn,pair=pair,tier=tier,n=len(S),P_up20=(S.netp>=20).mean(),P_down20=(S.netp<=-20).mean(),P_inside=(S.netp.abs()<20).mean()))
    # Part B
    B_=val[(val.tier=="big")&(val.cpp.abs()>=0.25*val.scale)].copy(); B_["gain"]=np.sign(B_.cpp)*(B_.netp-B_.cpp)/B_.scale; B_["gain_pips"]=np.sign(B_.cpp)*(B_.netp-B_.cpp)
    g=B_.gain.values; mu=g.mean(); u,inv=np.unique(B_.dstr.values,return_inverse=True); sm=np.bincount(inv,weights=g-mu); ct=np.bincount(inv).astype(float)
    rng=np.random.default_rng(20261220); ix=rng.integers(0,len(u),(10000,len(u))); stat=sm[ix].sum(1)/ct[ix].sum(1)
    pc=float((stat>=mu).mean()); pr=float((stat<=mu).mean())
    resB.append(dict(win=wn,n=len(B_),mean_gain_scale_units=mu,mean_gain_pips=B_.gain_pips.mean(),hit=(g>0).mean(),p_cont=pc,p_rev=pr,pass_cont=(len(B_)>=150)&(mu>0)&(pc<0.05/8),pass_rev=(len(B_)>=150)&(mu<0)&(pr<0.05/8)))
    for pr_,S in B_.groupby("pair"): resB.append(dict(win=wn+"|"+pr_+"(report only)",n=len(S),mean_gain_scale_units=S.gain.mean(),mean_gain_pips=S.gain_pips.mean(),hit=(S.gain>0).mean()))
pd.set_option("display.width",220)
A1=pd.DataFrame(resA1); A2=pd.DataFrame(resA2); Bt=pd.DataFrame(resB); T=pd.DataFrame(tiers)
A1.to_csv("/home/claude/results_val_f6_A1.csv",index=False); A2.to_csv("/home/claude/results_val_f6_A2.csv",index=False); Bt.to_csv("/home/claude/results_val_f6_B.csv",index=False); T.to_csv("/home/claude/results_val_f6_tier_odds.csv",index=False)
print("\nA1 move-size skill (alpha .0125)\n",A1.round(4).to_string(index=False)); print("\nA2 big minus quiet tier, P(|net|>=20)\n",A2.round(4).to_string(index=False))
print("\nB direction after opening stretch, big-tier days (alpha .00625)\n",Bt.round(4).to_string(index=False)); print("\nTier odds (report)\n",T.round(2).to_string(index=False))
