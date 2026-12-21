import sys, glob, json, hashlib, numpy as np, pandas as pd
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP
lp=f"{ROOT}/preregistration/family4_v1.0_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
print("lock verified",flush=True)
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; NY="America/New_York"; V0="2024-01-01"; ALPHA=0.05/12
def boot_p(x,day,B=10000,seed=20261218):
    x=np.asarray(x,float); mu=x.mean(); u,inv=np.unique(day,return_inverse=True)
    s=np.bincount(inv,weights=x-mu); c=np.bincount(inv).astype(float); rng=np.random.default_rng(seed)
    ix=rng.integers(0,len(u),(B,len(u))); stat=s[ix].sum(1)/c[ix].sum(1)
    return float((stat>=mu).mean())
rows=[]
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="validation"); pip=PIP[pair]; a=b.a; n=b.n
    mc=(a["bid_c"]+a["ask_c"])/2/pip; mh=(a["bid_h"]+a["ask_h"])/2/pip; ml=(a["bid_l"]+a["ask_l"])/2/pip; mo=(a["bid_o"]+a["ask_o"])/2/pip
    spread=float(np.nanmedian((a["ask_c"]-a["bid_c"])/pip))
    valid=~np.isnan(mc); vi=np.flatnonzero(valid); seg=np.full(n,-1); seg[vi]=np.concatenate([[0],np.cumsum(np.diff(vi)>30)])
    idx=np.maximum.accumulate(np.where(valid,np.arange(n),0)); f=mc[idx]; fh=np.where(valid,mh,f); fl=np.where(valid,ml,f); segf=seg[idx]
    last=np.maximum.accumulate(np.where(valid,np.arange(n),-10**9)); segf=np.where((np.arange(n)-last)>30,-1,segf)
    tt=pd.to_datetime((b.t0+np.arange(n))*60,unit="s",utc=True).tz_convert(NY); nyday=np.asarray(tt.date.astype(str)); inval=nyday>=V0
    ar=np.arange(n); base=(segf>=0)&(ar>=130)&(ar<n-130)
    # H_a, H_b
    PH=pd.Series(fh).shift(1).rolling(60,min_periods=50).max().values; PL=pd.Series(fl).shift(1).rolling(60,min_periods=50).min().values
    for hid,sel_hold,sel_fake in (("H_a",True,False),("H_b",False,True)):
        gains=[];days=[]
        for side in ("high","low"):
            if side=="high": brk=base&(fh>PH); over=fh-PH; fake=brk&(f<PH); hold=brk&(f>PH); sg=-1
            else: brk=base&(fl<PL); over=PL-fl; fake=brk&(f>PL); hold=brk&(f<PL); sg=1
            m=(hold if sel_hold else fake&(over>3))&inval
            ii=np.flatnonzero(m); keep=[];li=-99
            for k in ii:
                if k-li>=10: keep.append(k); li=k
            ii=np.array(keep,int); ii=ii[segf[ii+30]==segf[ii]]
            gains.append((f[ii+30]-f[ii])*sg); days.append(nyday[ii])
        g=np.concatenate(gains); d=np.concatenate(days)
        rows.append(dict(pair=pair,hyp=hid,n=len(g),mean_gain_pips=g.mean(),p_one_sided=boot_p(g,d),median_spread_pips=spread))
    # H_c  (cutoff from development sample)
    d_=np.abs(np.diff(f,prepend=f[0])); cs=np.cumsum(d_)
    cand=np.flatnonzero((ar%15==0)&(segf>=0)&(ar>=130)&(ar<n-130)); cand=cand[segf[cand]==segf[cand-60]]
    mv=f[cand]-f[cand-60]; er=np.abs(mv)/np.maximum(cs[cand]-cs[cand-60],1e-9); dev=nyday[cand]<V0; cut=np.quantile(er[dev],2/3)
    sel=(er>=cut)&~dev&(segf[cand+15]==segf[cand]); ii=cand[sel]; g=-(f[ii+15]-f[ii])*np.sign(mv[sel])
    rows.append(dict(pair=pair,hyp="H_c",n=len(g),mean_gain_pips=g.mean(),p_one_sided=boot_p(g,nyday[ii]),median_spread_pips=spread))
    # H_d zones
    k5=(ar+b.t0)//5; df=pd.DataFrame({"k":k5,"o":mo,"h":mh,"l":ml,"c":mc}).dropna().groupby("k").agg(o=("o","first"),h=("h","max"),l=("l","min"),c=("c","last"))
    kk=df.index.values; o5,h5,l5,c5=df.o.values,df.h.values,df.l.values,df.c.values
    tr=np.maximum(h5-l5,np.maximum(np.abs(h5-np.roll(c5,1)),np.abs(l5-np.roll(c5,1)))); atr=pd.Series(tr).rolling(14).mean().values
    ev=[];ld=-99;ls=-99
    for i in range(20,len(kk)-4):
        if kk[i+3]-kk[i]!=3 or np.isnan(atr[i]): continue
        imp=c5[i+3]-o5[i]
        if c5[i]<o5[i] and imp>=2*atr[i] and l5[i+1:i+4].min()>l5[i] and i-ld>=12: ev.append((1,i,o5[i])); ld=i
        elif c5[i]>o5[i] and -imp>=2*atr[i] and h5[i+1:i+4].max()<h5[i] and i-ls>=12: ev.append((-1,i,o5[i])); ls=i
    g=[];dy=[]
    for dirn,i,edge in ev:
        e=int((kk[i+3]+1)*5-b.t0); lo,hi=e+15,min(e+1440,n-130)
        if lo>=hi or segf[min(e,n-1)]<0: continue
        w=(fl[lo:hi]<=edge) if dirn==1 else (fh[lo:hi]>=edge)
        if not w.any(): continue
        k=lo+int(np.argmax(w))
        if segf[k]!=segf[e] or k+61>=n or nyday[k]<V0: continue
        g.append(-(f[k+60]-edge)*dirn); dy.append(nyday[k])
    g=np.array(g); rows.append(dict(pair=pair,hyp="H_d",n=len(g),mean_gain_pips=g.mean(),p_one_sided=boot_p(g,np.array(dy)),median_spread_pips=spread))
    print(pair,"done",flush=True)
r=pd.DataFrame(rows); r["pass"]=(r.n>=200)&(r.mean_gain_pips>0)&(r.p_one_sided<ALPHA); r.to_csv("/home/claude/results_val_f4.csv",index=False)
pd.set_option("display.width",200); print(r.round(4).to_string(index=False)); print("alpha",round(ALPHA,5),"PASSES",int(r["pass"].sum()))
