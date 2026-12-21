"""EXPLORATORY directional-bias scan, DEVELOPMENT 2020-2023, GROSS (no costs), mid prices. Three source-derived ideas."""
import sys, glob, numpy as np, pandas as pd
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
NY="America/New_York"
def clus_t(x,day):
    x=np.asarray(x,float); n=len(x)
    if n<30: return np.nan
    mu=x.mean(); s=pd.Series(x-mu).groupby(day).sum().values
    se=np.sqrt((s**2).sum())/n
    return mu/se if se>0 else np.nan
out=[]
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="development"); pip=PIP[pair]; a=b.a
    mc=(a["bid_c"]+a["ask_c"])/2/pip; mh=(a["bid_h"]+a["ask_h"])/2/pip; ml=(a["bid_l"]+a["ask_l"])/2/pip; mo=(a["bid_o"]+a["ask_o"])/2/pip
    n=b.n; valid=~np.isnan(mc)
    # segments: new segment after a gap > 30 min
    vi=np.flatnonzero(valid); seg=np.full(n,-1); sid=np.concatenate([[0],np.cumsum(np.diff(vi)>30)]); seg[vi]=sid
    # forward-fill inside segments
    idx=np.where(valid,np.arange(n),0); idx=np.maximum.accumulate(idx); f=mc[idx]; fh=np.where(valid,mh,f); fl=np.where(valid,ml,f)
    segf=seg[idx]; segf[:vi[0]]=-1
    # fill seg ids for gap minutes using ffilled segment but mark gap>30 as invalid
    last=np.where(valid,np.arange(n),-10**9); last=np.maximum.accumulate(last); stale=(np.arange(n)-last)>30
    segf=np.where(stale,-1,segf)
    t_utc=pd.to_datetime((b.t0+np.arange(n))*60,unit="s",utc=True); nyt=t_utc.tz_convert(NY); nyhour=np.asarray(nyt.hour); nyday=np.asarray(nyt.date.astype(str))
    def sess(h):
        return np.select([ (h>=20)|(h<2),(h>=2)&(h<5),(h>=5)&(h<7),(h>=7)&(h<9),(h==9),(h>=10)&(h<12)],["ASIA","LONDON","PRE-NY","NY","MID","LCLOSE"],"OTHER")
    S=sess(nyhour)
    # ---------- H1: efficiency ratio regime ----------
    d=np.abs(np.diff(f,prepend=f[0])); cs=np.cumsum(d)
    cand=np.flatnonzero((np.arange(n)%15==0)&(segf>=0)&(np.arange(n)>=130)&(np.arange(n)<n-130))
    for N in (30,60,120):
        i=cand; ok=(segf[i]==segf[i-N]); i=i[ok]
        mv=f[i]-f[i-N]; er=np.abs(mv)/np.maximum(cs[i]-cs[i-N],1e-9); sg=np.sign(mv)
        lo,hi=np.quantile(er,[1/3,2/3])
        for h in (15,30,60,120):
            ok=(segf[i+h]==segf[i]); fw=(f[i+h]-f[i])[ok]*sg[ok]; e=er[ok]; dd=nyday[i][ok]; ss=S[i][ok]
            for nm,mask in (("low_ER(consol)",e<=lo),("mid",(e>lo)&(e<hi)),("high_ER(direction)",e>=hi)):
                out.append(dict(pair=pair,test="H1_ER",N=N,h=h,bucket=nm,sess="ALL",n=int(mask.sum()),mean_signed_pips=fw[mask].mean(),t=clus_t(fw[mask],dd[mask])))
            if N==60 and h==60:
                for sn in ["ASIA","LONDON","NY","LCLOSE"]:
                    for nm,mask in (("low_ER(consol)",e<=lo),("high_ER(direction)",e>=hi)):
                        m2=mask&(ss==sn); out.append(dict(pair=pair,test="H1_ER",N=N,h=h,bucket=nm,sess=sn,n=int(m2.sum()),mean_signed_pips=fw[m2].mean(),t=clus_t(fw[m2],dd[m2])))
    # ---------- H3: overshoot of N-min high/low then close back inside ("stop-run") ----------
    N=60; sh=pd.Series(fh); PH=sh.shift(1).rolling(N,min_periods=50).max().values; PL=pd.Series(fl).shift(1).rolling(N,min_periods=50).min().values
    base=(segf>=0)&(np.arange(n)>=130)&(np.arange(n)<n-130)
    for side in ("high","low"):
        if side=="high": brk=base&(fh>PH); over=fh-PH; fake=brk&(f<PH); hold=brk&(f>PH)
        else: brk=base&(fl<PL); over=PL-fl; fake=brk&(f>PL); hold=brk&(f<PL)
        sgn=-1 if side=="high" else 1   # direction of reversal
        for lab,mask in (("fakeout_small<=3p",fake&(over<=3)),("fakeout_big>3p",fake&(over>3)),("close_beyond_hold",hold)):
            ii=np.flatnonzero(mask)
            # thin: keep events >=10 min apart
            keep=[];last_i=-99
            for k in ii:
                if k-last_i>=10: keep.append(k); last_i=k
            ii=np.array(keep,int)
            for h in (15,30,60):
                ok=segf[ii+h]==segf[ii]; j=ii[ok]
                dirn=sgn if lab.startswith("fake") else -sgn   # reversal for fakeouts, continuation for holds
                fw=(f[j+h]-f[j])*dirn
                out.append(dict(pair=pair,test=f"H3_{side}",N=60,h=h,bucket=lab,sess="ALL",n=len(j),mean_signed_pips=fw.mean(),t=clus_t(fw,nyday[j])))
    # ---------- H2: supply/demand zones on 5-min bars ----------
    k5=(np.arange(n)+b.t0)//5; df=pd.DataFrame({"k":k5,"o":mo,"h":mh,"l":ml,"c":mc}).dropna().groupby("k").agg(o=("o","first"),h=("h","max"),l=("l","min"),c=("c","last"),)
    kk=df.index.values; o5,h5,l5,c5=df.o.values,df.h.values,df.l.values,df.c.values
    tr=np.maximum(h5-l5,np.maximum(np.abs(h5-np.roll(c5,1)),np.abs(l5-np.roll(c5,1)))); atr=pd.Series(tr).rolling(14).mean().values
    ev=[]; last_d=-99; last_s=-99
    for i in range(20,len(kk)-4):
        if kk[i+3]-kk[i]!=3 or np.isnan(atr[i]): continue   # contiguous bars only
        imp=c5[i+3]-o5[i]
        if c5[i]<o5[i] and imp>=2*atr[i] and l5[i+1:i+4].min()>l5[i] and i-last_d>=12:   # demand
            ev.append((+1,i,o5[i],l5[i],imp/atr[i])); last_d=i
        elif c5[i]>o5[i] and -imp>=2*atr[i] and h5[i+1:i+4].max()<h5[i] and i-last_s>=12:  # supply
            ev.append((-1,i,o5[i],h5[i],-imp/atr[i])); last_s=i
    rows=[]
    for dirn,i,edge,other,spd in ev:
        e_min=int((kk[i+3]+1)*5-b.t0)       # first minute after the impulse
        lo_,hi_=e_min+15,min(e_min+1440,n-130)
        if lo_>=hi_ or segf[min(e_min,n-1)]<0: continue
        w=(fl[lo_:hi_]<=edge) if dirn==1 else (fh[lo_:hi_]>=edge)
        if not w.any(): continue
        k=lo_+int(np.argmax(w))
        if segf[k]!=segf[e_min] or k+121>=n: continue
        zone_h=abs(edge-other)
        res=dict(dirn=dirn,spd=spd,arrive=k-e_min,zone_h=zone_h,day=nyday[k],sess=S[k])
        for h in (30,60,120):
            res[f"r{h}"]=(f[k+h]-edge)*dirn
        res["mfe60"]=((fh[k:k+60].max()-edge) if dirn==1 else (edge-fl[k:k+60].min()))
        res["mae60"]=((edge-fl[k:k+60].min()) if dirn==1 else (fh[k:k+60].max()-edge))
        rows.append(res)
    z=pd.DataFrame(rows); z["fast_dep"]=z.spd>=z.spd.median(); z["fast_arr"]=z.arrive<=z.arrive.median()
    for nm,m in (("all",np.ones(len(z),bool)),("fast_departure",z.fast_dep.values),("slow_departure",~z.fast_dep.values),("fast_arrival",z.fast_arr.values),("slow_arrival",~z.fast_arr.values),("demand_only",z.dirn.values==1),("supply_only",z.dirn.values==-1)):
        for h in (30,60,120):
            s=z[m]; out.append(dict(pair=pair,test="H2_zone_reversal",N=0,h=h,bucket=nm,sess="ALL",n=len(s),mean_signed_pips=s[f"r{h}"].mean(),t=clus_t(s[f"r{h}"].values,s.day.values)))
    out.append(dict(pair=pair,test="H2_zone_info",N=0,h=60,bucket="median_zone_height_pips|mean_MFE60|mean_MAE60",sess="ALL",n=len(z),mean_signed_pips=float(z.zone_h.median()),t=float(z.mfe60.mean()*1000+z.mae60.mean())))
    print(pair,"done: zones",len(z),flush=True)
r=pd.DataFrame(out); r.to_csv("/home/claude/explore/bias_scan_dev.csv",index=False)
pd.set_option("display.width",220)
print(r[(r.test=="H1_ER")&(r.sess=="ALL")&(r.N==60)].pivot_table(index=["pair","bucket"],columns="h",values=["mean_signed_pips","t"]).round(2).to_string())
print(r[(r.test=="H1_ER")&(r.sess!="ALL")].pivot_table(index=["pair","sess"],columns="bucket",values=["mean_signed_pips","t"]).round(2).to_string())
print(r[r.test.str.startswith("H3")].pivot_table(index=["pair","test","bucket"],columns="h",values=["n","mean_signed_pips","t"]).round(2).to_string())
print(r[r.test=="H2_zone_reversal"].pivot_table(index=["pair","bucket"],columns="h",values=["n","mean_signed_pips","t"]).round(2).to_string())
