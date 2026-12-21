import sys, glob, numpy as np, pandas as pd
from datetime import date, timedelta
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP, local_to_utc_minute
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
def ct(x,day):
    x=np.asarray(x,float)
    if len(x)<30: return np.nan
    mu=x.mean(); s=pd.Series(x-mu).groupby(day).sum().values; return mu/(np.sqrt((s**2).sum())/len(x))
pd.set_option("display.width",230)
Aall=[];Ball=[]
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="development"); a=b.a; pip=PIP[pair]; n=b.n
    mc=(a["bid_c"]+a["ask_c"])/2/pip; mh=(a["bid_h"]+a["ask_h"])/2/pip; ml=(a["bid_l"]+a["ask_l"])/2/pip; sp=(a["ask_c"]-a["bid_c"])/pip
    valid=~np.isnan(mc); vi=np.flatnonzero(valid); seg=np.full(n,-1); seg[vi]=np.concatenate([[0],np.cumsum(np.diff(vi)>30)])
    idx=np.maximum.accumulate(np.where(valid,np.arange(n),0)); f=mc[idx]; fh=np.where(valid,mh,f); fl=np.where(valid,ml,f); segf=seg[idx]
    last=np.maximum.accumulate(np.where(valid,np.arange(n),-10**9)); segf=np.where((np.arange(n)-last)>30,-1,segf)
    tt=pd.to_datetime((b.t0+np.arange(n))*60,unit="s",utc=True).tz_convert("America/New_York"); day=np.asarray(tt.date.astype(str)); hr=np.asarray(tt.hour)
    ar=np.arange(n); base=(segf>=0)&(ar>=130)&(ar<n-200)
    PH=pd.Series(fh).shift(1).rolling(60,min_periods=50).max().values; PL=pd.Series(fl).shift(1).rolling(60,min_periods=50).min().values
    # ---- B: micro-fade conditions ----
    rec=[]
    for side in (1,-1):
        m=base&((f>PH) if side==1 else (f<PL)); ii=np.flatnonzero(m); li=-99
        for k in ii:
            if k-li<10: continue
            li=k; dist=(f[k]-PH[k]) if side==1 else (PL[k]-f[k])
            if segf[k+60]!=segf[k]: continue
            rec.append(dict(k=k,day=day[k],side="up_break" if side==1 else "down_break",hr=hr[k],dist=dist,rng=PH[k]-PL[k],spr=sp[k],g15=-side*(f[k+15]-f[k]),g30=-side*(f[k+30]-f[k]),g60=-side*(f[k+60]-f[k])))
    d=pd.DataFrame(rec); d["sess"]=np.select([(d.hr>=20)|(d.hr<2),(d.hr>=2)&(d.hr<5),(d.hr>=5)&(d.hr<7),(d.hr>=7)&(d.hr<9),(d.hr==9),(d.hr>=10)&(d.hr<12)],["ASIA","LONDON","PRE-NY","NY","MID","LCLOSE"],"OTHER")
    d["distb"]=pd.cut(d.dist,[-1,0.5,1.5,3,1e9],labels=["<0.5","0.5-1.5","1.5-3",">3"]); d["rngb"]=pd.qcut(d.rng,3,labels=["low_vol","mid_vol","high_vol"]); d["sprb"]=pd.qcut(d.spr.rank(method="first"),3,labels=["narrow_spr","mid_spr","wide_spr"])
    d["pair"]=pair; Ball.append(d)
    print(f"\n##### {pair}: micro-fade conditions (gross pips gained 30 min after, n events {len(d)}; spread median {d.spr.median():.2f}) #####")
    for col in ("sess","distb","rngb","sprb","side"):
        t=d.groupby(col,observed=True).apply(lambda s:pd.Series(dict(n=len(s),g15=s.g15.mean(),g30=s.g30.mean(),g60=s.g60.mean(),t30=ct(s.g30,s.day)))).round(2); print(t.to_string()); print()
    # ---- A: Asian-range sweep & reversal at London open ----
    out=[]; dd=date(2020,1,1)
    while dd<=date(2023,12,31):
        d0=dd; dd+=timedelta(days=1)
        if d0.weekday()>4: continue
        u0=local_to_utc_minute(d0-timedelta(days=1),"20:00"); u1=local_to_utc_minute(d0,"00:00"); u2=local_to_utc_minute(d0,"02:00"); u3=local_to_utc_minute(d0,"05:00")
        if None in (u0,u1,u2,u3): continue
        i0,i1,i2,i3=[b.index_of(u) for u in (u0,u1,u2,u3)]
        if min(i0,i1,i2,i3)<0 or i3+200>=n: continue
        AH=np.nanmax(mh[i0:i1]); AL=np.nanmin(ml[i0:i1])
        if np.isnan(AH) or AH-AL<5: continue
        done=False
        for k in range(i2,i3):
            if done: break
            for side in (1,-1):
                sweep=(fh[k]>AH) if side==1 else (fl[k]<AL)
                if not sweep: continue
                ext=(fh[k]-AH) if side==1 else (AL-fl[k])
                for j in range(k,min(k+15,i3+15)):
                    back=(f[j]<AH) if side==1 else (f[j]>AL)
                    if back:
                        ent=f[j]; sgn=-side
                        path_h=fh[j+1:j+181]; path_l=fl[j+1:j+181]
                        mfe=(ent-path_l.min()) if sgn==-1 else (path_h.max()-ent)
                        res=dict(day=day[j],side="swept_high" if side==1 else "swept_low",ext=ext,width=AH-AL,mfe180=mfe,mae180=((path_h.max()-ent) if sgn==-1 else (ent-path_l.min())))
                        for h in (60,120,180): res[f"g{h}"]=sgn*(f[j+h]-ent)
                        for T,S in ((15,15),(20,15),(30,20)):
                            hit=0
                            for q in range(180):
                                up=fh[j+1+q]-ent; dn=ent-fl[j+1+q]; fav=dn if sgn==-1 else up; adv=up if sgn==-1 else dn
                                if adv>=S: hit=-1;break
                                if fav>=T: hit=1;break
                            res[f"hit{T}_{S}"]=hit
                        out.append(res); done=True; break
                if done: break
    A=pd.DataFrame(out); A["pair"]=pair; Aall.append(A)
    print(f"##### {pair}: Asian(20-00) range sweep at London 02-05 then close back inside -> trade toward the range; events {len(A)} (of ~1000 days) #####")
    if len(A):
        print(A[["g60","g120","g180","mfe180","mae180"]].mean().round(2).to_dict(),"t120",round(ct(A.g120,A.day),2),"hit-rate(T=20/S=15 hit target first)",round((A["hit20_15"]==1).mean(),3),"stop first",round((A["hit20_15"]==-1).mean(),3),"| T15/S15",round((A["hit15_15"]==1).mean(),3),"| T30/S20",round((A["hit30_20"]==1).mean(),3))
pd.concat(Ball).to_csv("/home/claude/explore/microfade_conditions_dev.csv",index=False); pd.concat(Aall).to_csv("/home/claude/explore/asian_sweep_dev.csv",index=False)
