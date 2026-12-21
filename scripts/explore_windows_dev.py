"""EXPLORATORY (descriptive, development 2020-2023 only; no pass/fail). Window shape stats vs same-length windows at all hourly starts."""
import sys, glob, numpy as np, pandas as pd
from datetime import date, timedelta
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP, local_to_utc_minute
from forex_study.panel import _is_open_ny
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
REAL={"ASIAN_20-00":(20,240),"ASIAN_19-00":(19,300),"LONDON_02-05":(2,180),"NY_07-09":(7,120),"LCLOSE_10-12":(10,120),"MIDMORN_09-10":(9,60)}
d0,d1=date(2020,1,1),date(2023,12,31)
rows=[]
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="development"); a=b.a; pip=PIP[pair]
    mc=(a["bid_c"]+a["ask_c"])/2/pip; mh=(a["bid_h"]+a["ask_h"])/2/pip; ml=(a["bid_l"]+a["ask_l"])/2/pip
    def stats(start_h,L):
        out=[]; d=d0
        while d<=d1:
            u=local_to_utc_minute(d,f"{start_h:02d}:00") if True else None
            d+=timedelta(days=1)
            if u is None: continue
            i=b.index_of(u)
            if i<0 or i+L>b.n or not _is_open_ny(u) : continue
            sl=slice(i,i+L); c=mc[sl]
            if np.isnan(c).mean()>0.2 or np.isnan(c[0:5]).all() or np.isnan(c[-5:]).all(): continue
            o=c[~np.isnan(c)][0]; e=c[~np.isnan(c)][-1]
            hi=np.nanmax(mh[sl]); lo=np.nanmin(ml[sl])
            up,dn=hi-o,o-lo; ret=e-o; k=L//2; h1=mc[i:i+k]; h2=mc[i+k:i+L]
            r1=h1[~np.isnan(h1)][-1]-o if (~np.isnan(h1)).any() else np.nan
            r2=e-h1[~np.isnan(h1)][-1] if (~np.isnan(h1)).any() else np.nan
            ex=max(up,dn); exdir=1 if up>=dn else -1
            out.append((hi-lo,ret,ex,exdir,r1,r2,up,dn))
        return np.array(out)
    for name,(h,L) in list(REAL.items())+[(f"PL_{h:02d}_{L}",(h,L)) for L in (240,180,120) for h in range(24) if (h,L) not in REAL.values()]:
        s=stats(h,L)
        if len(s)<300: continue
        rng,ret,ex,exd,r1,r2,up,dn=s.T
        rt=(ex>=15)&(np.abs(ret)<=0.25*ex)          # excursion >=15 then back near the open
        retr=(ex>=15)&(ret*exd<=0.3*ex)             # gave back >=70% of the peak excursion
        cont=np.sign(r1)*np.sign(r2); m=np.sign(r1)!=0
        rows.append(dict(pair=pair,win=name,L=L,real=not name.startswith("PL"),n=len(s),range_mean=rng.mean(),range_med=np.median(rng),
            p_rng15=(rng>=15).mean(),p_rng20=(rng>=20).mean(),absret_mean=np.abs(ret).mean(),end_vs_open_ratio=np.abs(ret).mean()/rng.mean(),
            roundtrip=rt.mean(),gaveback70=retr.mean(),cont_rate=(cont[m]>0).mean(),cont_corr=np.corrcoef(r1[m],r2[m])[0,1] if m.sum()>10 else np.nan,
            mean_ret=ret.mean()))
    print(pair,"done",flush=True)
df=pd.DataFrame(rows); df.to_csv("/home/claude/explore/window_stats_dev.csv",index=False)
pd.set_option("display.width",250)
r=df[df.real]; print(r.drop(columns=["real"]).round(3).to_string(index=False))
# rank of each real window vs same-length placebo windows (same pair)
print("\nRank among same-length windows (1 = highest); ties n/a:")
for _,x in r.iterrows():
    pl=df[(~df.real)&(df.pair==x.pair)&(df.L==x.L)]
    if len(pl)==0: continue
    print(x.pair,x.win,"range",int((pl.range_mean>x.range_mean).sum()+1),"/",len(pl)+1,"| roundtrip",int((pl.roundtrip>x.roundtrip).sum()+1),"| gaveback70",int((pl.gaveback70>x.gaveback70).sum()+1),"| cont_corr",int((pl.cont_corr>x.cont_corr).sum()+1))
