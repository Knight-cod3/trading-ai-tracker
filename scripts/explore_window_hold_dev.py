import sys, glob, numpy as np, pandas as pd
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
WINS={"LONDON_02-05":(2,5),"NY_07-09":(7,9),"LCLOSE_10-12":(10,12),"ASIAN_20-00":(20,24)}
rows=[]
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="development"); a=b.a; pip=PIP[pair]; n=b.n
    mc=(a["bid_c"]+a["ask_c"])/2/pip; mh=(a["bid_h"]+a["ask_h"])/2/pip; ml=(a["bid_l"]+a["ask_l"])/2/pip
    valid=~np.isnan(mc); vi=np.flatnonzero(valid); seg=np.full(n,-1); seg[vi]=np.concatenate([[0],np.cumsum(np.diff(vi)>30)])
    idx=np.maximum.accumulate(np.where(valid,np.arange(n),0)); f=mc[idx]; fh=np.where(valid,mh,f); fl=np.where(valid,ml,f); segf=seg[idx]
    last=np.maximum.accumulate(np.where(valid,np.arange(n),-10**9)); segf=np.where((np.arange(n)-last)>30,-1,segf)
    tt=pd.to_datetime((b.t0+np.arange(n))*60,unit="s",utc=True).tz_convert("America/New_York"); hr=np.asarray(tt.hour); mi=np.asarray(tt.minute); day=np.asarray(tt.date.astype(str))
    ar=np.arange(n); base=(segf>=0)&(ar>=130)&(ar<n-400)
    PH=pd.Series(fh).shift(1).rolling(60,min_periods=50).max().values; PL=pd.Series(fl).shift(1).rolling(60,min_periods=50).min().values
    up=base&(f>PH)&((f-PH)>=1.5); dn=base&(f<PL)&((PL-f)>=1.5)
    for wn,(h0,h1) in WINS.items():
        tm=(hr*60+mi); s0=h0*60; s1=(h1*60 if h1<24 else 1440)
        inwin=(tm>=s0)&(tm<s1-20)
        first={}
        for k in np.flatnonzero((up|dn)&inwin):
            dk=day[k]
            if dk not in first: first[dk]=(k,-1 if up[k] else 1)
        for stop in (None,10,20):
            res=[]
            for dk,(k,dr) in first.items():
                end=k+(s1-tm[k])-1
                if end>=n or segf[end]!=segf[k]: continue
                ent=f[k]; out=None
                if stop:
                    for q in range(k+1,end+1):
                        adv=(ent-fl[q]) if dr==1 else (fh[q]-ent)
                        if adv>=stop: out=-stop;break
                if out is None: out=dr*(f[end]-ent)
                res.append(out)
            r=np.array(res)
            if len(r)>50: rows.append(dict(pair=pair,window=wn,stop=stop or "none",n=len(r),mean_pips=r.mean(),hit=(r>0).mean(),t=r.mean()/(r.std(ddof=1)/np.sqrt(len(r))),p10=np.percentile(r,10),p90=np.percentile(r,90)))
R=pd.DataFrame(rows).round(2); R.to_csv("/home/claude/explore/window_hold_dev.csv",index=False); pd.set_option("display.width",200); print(R.to_string(index=False))
