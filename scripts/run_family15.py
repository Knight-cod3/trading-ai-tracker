"""Family 15 - six historical screens of models from published/practitioner work (N1a, N1b, N2, N3, N4, N7). One shot, locked."""
import sys, glob, json, hashlib, os, warnings, numpy as np, pandas as pd
from datetime import date, timedelta
from zoneinfo import ZoneInfo
warnings.filterwarnings("ignore")
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
lp=f"{ROOT}/preregistration/family15_v1.0_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
mk=f"{ROOT}/preregistration/RUN_STARTED_family15.txt"; assert not os.path.exists(mk),"already run"; open(mk,"w").write("started\n"); print("lock verified",flush=True)
from forex_study.bars import load_pair
from forex_study.sim import PIP, local_to_utc_minute
from forex_study.panel import _is_open_ny
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; PAIRS=("EURUSD","GBPUSD","USDJPY"); EV=np.unique(np.load(ROOT+"/calendar/events_tier1_epoch_min.npy"))
W={"ASIA":("20:00",240),"LONDON":("02:00",180),"NY":("07:00",120),"LCLOSE":("10:00",120)}; NY=ZoneInfo("America/New_York"); rng=np.random.default_rng(20261220)
D0,D1=date(2020,1,1),date(2026,12,11); ALPHA=0.05/6
def boot_p(hit,days,B=10000):
    ud,inv=np.unique(days,return_inverse=True); s=np.bincount(inv,hit-0.5); c=np.bincount(inv); idx=rng.integers(0,len(ud),(B,len(ud))); m=s[idx].sum(1)/c[idx].sum(1); return float((m<=0).mean())
def lastvalid(x,j,back=4320):
    seg=x[max(0,j-back):j+1]; ok=np.flatnonzero(~np.isnan(seg)); return seg[ok[-1]] if len(ok) else np.nan
ev=[]
for p in PAIRS:
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True); a=b.a; pip=PIP[p]
    mo,mh,ml,mc=[(a["bid_"+k]+a["ask_"+k])/2/pip for k in "ohlc"]; n=b.n
    d=D0
    while d<=D1:
        if d.weekday()<5:
            for wn,(hhmm,L) in W.items():
                u=local_to_utc_minute(d,hhmm)
                if u is None or not _is_open_ny(u): continue
                i=b.index_of(u)
                if i<100000 or i+L>=n or np.isnan(mo[i]) or np.isnan(mc[i+L-1]): continue
                net=mc[i+L-1]-mo[i]; scored=abs(net)>=5; ysg=int(np.sign(net))
                j17=i-((u.astimezone(NY).hour-17)%24)*60-u.minute; c0=lastvalid(mc,j17-1)
                for nm,N in (("N1a",20),("N1b",60)):
                    cN=lastvalid(mc,j17-1-N*1440)
                    if scored and np.isfinite(c0) and np.isfinite(cN) and c0!=cN: ev.append(dict(test=nm,pair=p,day=d,win=wn,pred=int(np.sign(c0-cN)),y=ysg))
                if wn in ("LONDON","NY") and scored:
                    sh=mh[j17-1440:j17]; sl=ml[j17-1440:j17]
                    if np.isfinite(sh).any() and np.isfinite(c0):
                        H,Lw=np.nanmax(sh),np.nanmin(sl); loc=(c0-Lw)/(H-Lw) if H>Lw else np.nan
                        if loc>=0.7: ev.append(dict(test="N4",pair=p,day=d,win=wn,pred=1,y=ysg))
                        elif loc<=0.3: ev.append(dict(test="N4",pair=p,day=d,win=wn,pred=-1,y=ysg))
                if L>=60 and np.isfinite(mc[i+29]) and np.isfinite(mo[i+L-30]):
                    f30=mc[i+29]-mo[i]; l30=mc[i+L-1]-mo[i+L-30]
                    if abs(f30)>=3 and abs(l30)>=1: ev.append(dict(test="N2",pair=p,day=d,win=wn,pred=int(np.sign(f30)),y=int(np.sign(l30))))
            # N3: Asian range (prev evening 20:00 -> 02:00 NY), first close beyond it by >=1 pip between 03:00 and 04:00 NY
            uA=local_to_utc_minute(d-timedelta(days=1),"20:00"); u3=local_to_utc_minute(d,"03:00")
            if uA is not None and u3 is not None and _is_open_ny(u3):
                iA=b.index_of(uA); i3=b.index_of(u3)
                if iA>100000 and i3+130<n and np.isfinite(mh[iA:iA+360]).any():
                    hi,lo=np.nanmax(mh[iA:iA+360]),np.nanmin(ml[iA:iA+360])
                    for k in range(i3,i3+60):
                        if mc[k]>=hi+1 or mc[k]<=lo-1:
                            dr=1 if mc[k]>=hi+1 else -1; mv=mc[k+60]-mc[k]
                            if np.isfinite(mv) and abs(mv)>=3: ev.append(dict(test="N3",pair=p,day=d,win="LONDON",pred=dr,y=int(np.sign(mv))))
                            break
        d+=timedelta(days=1)
    # N7 post-news continuation
    t0=b.t0; ts=EV[(EV>t0+100000)&(EV<t0+n-60)]
    for t in ts:
        t=int(t)-t0; X=mo[t+5]-mo[t-1]; Y=mo[t+35]-mo[t+5]
        if np.isfinite(X) and np.isfinite(Y) and abs(X)>=5 and abs(Y)>=1:
            day=pd.Timestamp((t0+t)*60,unit="s",tz="UTC").tz_convert("America/New_York").date(); hr=pd.Timestamp((t0+t)*60,unit="s",tz="UTC").tz_convert("America/New_York").hour
            ev.append(dict(test="N7",pair=p,day=day,win=f"H{hr:02d}",pred=int(np.sign(X)),y=int(np.sign(Y))))
E=pd.DataFrame(ev); E["hit"]=(E.pred==E.y).astype(float); E["year"]=pd.to_datetime(E.day).dt.year; out=[]
for t,g in E.groupby("test"):
    n=len(g); hit=g.hit.mean(); p=boot_p(g.hit.values,g.day.values); byp={k:round(v.hit.mean(),4) for k,v in g.groupby("pair")}; byy={int(k):round(v.hit.mean(),4) for k,v in g.groupby("year")}
    full=[y for y in byy if y<=2025]; ys=sum(byy[y]>0.5 for y in full)/len(full) if full else 0
    r=dict(test=t,n=n,hit=round(hit,4),p=p,by_pair=byp,pairs_above=int(sum(v>0.5 for v in byp.values())),by_year=byy,share_full_years_above=round(ys,3),by_window={k:dict(n=len(v),hit=round(v.hit.mean(),4)) for k,v in g.groupby("win")})
    r["passed"]=bool(n>=300 and p<ALPHA and r["pairs_above"]>=2 and ys>=0.6); out.append(r); print(json.dumps(r,default=str),flush=True)
json.dump(out,open(f"{ROOT}/results/family15_results.json","w"),indent=1,default=str); E.to_csv(f"{ROOT}/results/family15_events.csv",index=False)
