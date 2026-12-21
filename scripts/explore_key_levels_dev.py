"""EXPLORATORY (development data only): do key levels (prior highs/lows on several timeframes) give a window-direction bias?
Levels use only COMPLETED bars (bar end < window start). Outcome = sign of window net move (close-open), |net|>=MINP pips."""
import sys, glob, numpy as np, pandas as pd
from datetime import date, timedelta
sys.path.insert(0,'.')
from forex_study.bars import load_pair
from forex_study import trend_pullback as tp
from forex_study.sim import PIP, local_to_utc_minute
from forex_study.panel import _is_open_ny
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
WIN={"ASIA_20-24":("20:00",240),"A2L_03-08":("03:00",300),"LONDON_02-05":("02:00",180),"NY_07-09":("07:00",120),"LCLOSE_10-12":("10:00",120)}
MINP=5
def last_done(bars,u): return int(np.searchsorted(bars.e.values,u,side="left"))-1     # last bar with e < u
def level_sets(B,u):
    S={}
    d=B["1D"]; j=last_done(d,u)
    if j>=20:
        S["D1_prev"]=(d.h[j],d.l[j]); S["D5"]=(d.h[j-4:j+1].max(),d.l[j-4:j+1].min()); S["D20"]=(d.h[j-19:j+1].max(),d.l[j-19:j+1].min())
    for f,nm in (("4h","H4"),("1h","H1")):
        b=B[f]; j=last_done(b,u)
        if j<30: continue
        S[nm+"_prevbar"]=(b.h[j],b.l[j])
        sh,sl=B["fr_"+f]; # swings confirmed at i+1 (bar j is last done, so i<=j-1)
        ih=np.flatnonzero(sh[:j]); il=np.flatnonzero(sl[:j])
        if len(ih) and len(il): S[nm+"_swing"]=(b.h[ih[-1]],b.l[il[-1]])
    return S
rows=[]
for pair in ("EURUSD","GBPUSD","USDJPY"):
    pip=PIP[pair]; bs=load_pair(pair,sorted(glob.glob(D+f"*{pair.lower()}_1m_20*.csv")),stage="development"); a=bs.a
    B=tp.bars_tf(a,bs.t0,("1D","4h","1h"))
    for f in ("4h","1h"): B["fr_"+f]=tp.fractals(B[f].h.values,B[f].l.values)
    for f in ("1D","4h","1h"):
        for c in "ohlc": B[f][c]=B[f][c].values
        B[f]["h"]=B[f]["h"]; 
    mo=(a["bid_o"]+a["ask_o"])/2; mc=(a["bid_c"]+a["ask_c"])/2
    d=date(2020,1,1)
    while d<=date(2023,12,31):
        for wn,(hhmm,L) in WIN.items():
            u=local_to_utc_minute(d,hhmm)
            if u is None or not _is_open_ny(u): continue
            i=bs.index_of(u)
            if i<3000 or i+L>=bs.n or np.isnan(mo[i]) or np.isnan(mc[i+L-1]): continue
            p0=mo[i]; net=(mc[i+L-1]-p0)/pip
            if abs(net)<MINP: continue
            um=int(u.timestamp()//60)-bs.t0
            S=level_sets(B,um+bs.t0 if False else um)
            r=dict(pair=pair,win=wn,day=d,net=net,y=1 if net>0 else -1,p0=p0)
            for nm,(H,Lw) in S.items():
                r[nm+"_H"]=H;r[nm+"_L"]=Lw
            rows.append(r)
        d+=timedelta(days=1)
df=pd.DataFrame(rows); print(len(df),"windows")
names=sorted({c[:-2] for c in df.columns if c.endswith("_H")})
res=[]
for pair in list(df.pair.unique())+["ALL"]:
  for wn in list(df.win.unique())+["ALL"]:
    d=df[((df.pair==pair)|(pair=="ALL"))&((df.win==wn)|(wn=="ALL"))]
    for nm in names:
        H=d[nm+"_H"]; Lw=d[nm+"_L"]; p=d.p0; ok=H.notna()&Lw.notna()
        up=np.where(H>p,H-p,np.inf); dn=np.where(Lw<p,p-Lw,np.inf)
        both=ok&np.isfinite(up)&np.isfinite(dn)
        toward=np.where(up<dn,1,-1)
        for tag,m,pred in (("toward_nearer",both,toward),("away_from_nearer",both,-toward),
                           ("above_high_cont",ok&(p>H),1),("below_low_cont",ok&(p<Lw),-1),
                           ("above_high_fade",ok&(p>H),-1),("below_low_fade",ok&(p<Lw),1)):
            m=np.asarray(m); n=int(m.sum())
            if n<150: continue
            yy=d.y.values[m]; pr=np.broadcast_to(pred,len(d))[m] if np.ndim(pred)==0 else pred[m]
            acc=(yy==pr).mean(); z=(acc-0.5)/np.sqrt(0.25/n)
            res.append(dict(pair=pair,win=wn,level=nm,rule=tag,n=n,acc=acc,z=z))
R=pd.DataFrame(res); R.to_csv("results/key_levels_dev_scan.csv",index=False)
print("tests",len(R)); 
pd.set_option("display.width",200)
print("ALL/ALL:"); print(R[(R.pair=="ALL")&(R.win=="ALL")].round(3).sort_values("z").to_string())
print("most extreme per-cell (|z|>3):"); print(R[R.z.abs()>3].round(3).sort_values("z").to_string())

print("\n--- Asia window, away_from_nearer (D1_prev, H4_swing) by pair / year, and by distance to nearer level (pips) ---")
d=df[df.win=="ASIA_20-24"].copy()
for nm in ("D1_prev","H4_swing"):
    H=d[nm+"_H"];Lw=d[nm+"_L"];p=d.p0; up=np.where(H>p,H-p,np.inf);dn=np.where(Lw<p,p-Lw,np.inf); both=np.isfinite(up)&np.isfinite(dn)
    x=d[both].copy(); x["pred"]=np.where(up[both]<dn[both],-1,1); x["hit"]=(x.pred==x.y); x["near"]=np.minimum(up[both],dn[both])/np.where(x.pair=="USDJPY",0.01,0.0001)
    x["year"]=pd.to_datetime(x.day).dt.year
    print(nm,"overall",round(x.hit.mean(),3),len(x))
    print(" by pair",x.groupby("pair").hit.agg(["mean","size"]).round(3).to_dict("index"))
    print(" by year",x.groupby("year").hit.agg(["mean","size"]).round(3).to_dict("index"))
    x["nb"]=pd.qcut(x.near,4,duplicates="drop"); print(" by distance quartile",x.groupby("nb").hit.agg(["mean","size"]).round(3).to_dict("index"))
