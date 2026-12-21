import sys, glob, numpy as np, pandas as pd
from datetime import date, timedelta
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP, local_to_utc_minute
from forex_study.panel import _is_open_ny
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
WIN={"A2L_03-08":("03:00",300),"LONDON_02-05":("02:00",180),"NY_07-09":("07:00",120),"LCLOSE_10-12":("10:00",120),"MIDMORN_09-10":("09:00",60),"ASIAN_20-00":("20:00",240)}
D0,D1=date(2020,1,1),date(2023,12,31)
tabs=[];preds=[]
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="development"); a=b.a; pip=PIP[pair]
    mo=(a["bid_o"]+a["ask_o"])/2/pip; mc=(a["bid_c"]+a["ask_c"])/2/pip; mh=(a["bid_h"]+a["ask_h"])/2/pip; ml=(a["bid_l"]+a["ask_l"])/2/pip
    def px(d,hhmm,arr=mo):
        u=local_to_utc_minute(d,hhmm)
        if u is None: return np.nan
        i=b.index_of(u)
        if i<0: return np.nan
        for k in range(6):
            if i+k<b.n and not np.isnan(arr[i+k]): return arr[i+k]
        return np.nan
    def win(d,hhmm,L):
        u=local_to_utc_minute(d,hhmm)
        if u is None or not _is_open_ny(u): return None
        i=b.index_of(u)
        if i<0 or i+L>b.n: return None
        o=px(d,hhmm); sl=slice(i,i+L); c=mc[sl]
        if np.isnan(o) or np.isnan(c).mean()>0.2: return None
        e=c[~np.isnan(c)][-1]; return dict(net=e-o,rng=np.nanmax(mh[sl])-np.nanmin(ml[sl]),open=o)
    days=[D0+timedelta(days=k) for k in range((D1-D0).days+1)]
    W={n:{d:win(d,s,L) for d in days} for n,(s,L) in WIN.items()}
    # reference table
    for n in WIN:
        v=[x for x in W[n].values() if x]; rg=np.array([x["rng"] for x in v]); nt=np.abs([x["net"] for x in v])
        tabs.append(dict(pair=pair,window=n,n=len(v),range_p25=np.percentile(rg,25),range_med=np.median(rg),range_p75=np.percentile(rg,75),range_p90=np.percentile(rg,90),
            net_med=np.median(nt),net_p75=np.percentile(nt,75),net_p90=np.percentile(nt,90),P_rng_ge20=(rg>=20).mean(),P_rng_ge30=(rg>=30).mean(),P_rng_ge50=(rg>=50).mean(),P_net_ge10=(nt>=10).mean(),P_net_ge20=(nt>=20).mean(),P_net_ge30=(nt>=30).mean()))
    # predictors
    ev_close={d:px(d,"17:00") for d in days+[D0-timedelta(days=k) for k in range(1,8)]}
    def prevday(d):
        p=d-timedelta(days=1)
        while p.weekday()>4: p-=timedelta(days=1)
        return p
    def add(pred,target,s_by_day,tag):
        r=[]
        for d,s in s_by_day.items():
            if s is None or s==0 or np.isnan(s): continue
            w=W[target].get(d)
            if w: r.append(np.sign(s)*w["net"])
        r=np.array(r)
        if len(r)>200: preds.append(dict(pair=pair,predictor=pred,target=target,tag=tag,n=len(r),mean_pips=r.mean(),hit=(r>0).mean(),t=r.mean()/(r.std(ddof=1)/np.sqrt(len(r)))))
    # P1 chain (same-day windows; Asian is previous evening -> shift date)
    for src,tgt in (("ASIAN_20-00","LONDON_02-05"),("ASIAN_20-00","A2L_03-08"),("LONDON_02-05","NY_07-09"),("A2L_03-08","NY_07-09"),("NY_07-09","LCLOSE_10-12"),("LONDON_02-05","LCLOSE_10-12")):
        s={}
        for d in days:
            dd=d-timedelta(days=1) if src.startswith("ASIAN") else d
            w=W[src].get(dd); s[d]=w["net"] if w else None
        add(f"prev_window:{src}",tgt,s,"cont")
    # P2 prior-day close-to-close (17:00 NY) 
    s={}
    for d in days:
        p1=prevday(d); p2=prevday(p1); a1,a2=ev_close.get(p1,px(p1,"17:00")),px(p2,"17:00")
        s[d]=(a1-a2) if not (np.isnan(a1) or np.isnan(a2)) else None
    for tgt in ("LONDON_02-05","A2L_03-08","NY_07-09","LCLOSE_10-12"): add("prior_day_move",tgt,s,"cont")
    # P3 distance from 5-day mean of 17:00 closes (reversion = opposite sign)
    s={}
    for d in days:
        cl=[];p=prevday(d)
        for _ in range(5):
            v=px(p,"17:00"); cl.append(v); p=prevday(p)
        cur=px(d,"02:00")
        s[d]=-(cur-np.nanmean(cl)) if not np.isnan(cur) and not np.all(np.isnan(cl)) else None
    for tgt in ("LONDON_02-05","A2L_03-08","NY_07-09","LCLOSE_10-12"): add("revert_to_5d_mean",tgt,s,"revert")
    print(pair,"done",flush=True)
pd.set_option("display.width",250)
T=pd.DataFrame(tabs).round(2); T.to_csv("/home/claude/explore/window_reference_dev.csv",index=False); print(T.to_string(index=False))
P=pd.DataFrame(preds); P.to_csv("/home/claude/explore/window_direction_preds_dev.csv",index=False)
print(P.round(3).sort_values("t",key=abs,ascending=False).head(25).to_string(index=False)); print("n tests",len(P),"| |t|>2:",int((P.t.abs()>2).sum()))
