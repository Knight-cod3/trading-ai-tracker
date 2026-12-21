"""Family 8 - scaled trend-pullback: DIRECTION test (does price reach +kR before -1R). Zero costs, mid prices. One shot."""
import sys, glob, json, hashlib, os, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
lp=f"{ROOT}/preregistration/family8_v1.0_LOCKED.json"; raw=open(lp).read(); pre=json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest()==open(lp.replace(".json",".sha256")).read().split()[0],"LOCK MISMATCH"
for k,v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}","rb").read()).hexdigest()==v,f"CODE CHANGED {k}"
mk=f"{ROOT}/preregistration/RUN_STARTED_family8.txt"
assert not os.path.exists(mk),"family 8 already run once"
open(mk,"w").write("started\n"); print("lock verified",flush=True)
from forex_study.bars import load_pair
from forex_study import trend_pullback as tp
from forex_study.sim import PIP
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy")
rng=np.random.default_rng(20261218); HOLD=480
def touch(mh,ml,e,d,entry,rd,k):
    """+1 win (target k*rd before stop rd), -1 loss (stop first or same minute), 0 timeout."""
    end=min(len(mh),e+HOLD); h=mh[e:end]; l=ml[e:end]
    if d==1: ht=np.flatnonzero(h>=entry+k*rd); hs=np.flatnonzero(l<=entry-rd)
    else: ht=np.flatnonzero(l<=entry-k*rd); hs=np.flatnonzero(h>=entry+rd)
    ft=ht[0] if len(ht) else 10**9; fs=hs[0] if len(hs) else 10**9
    if ft==10**9 and fs==10**9: return 0
    return 1 if ft<fs else -1
P=dict(tp.P_DEFAULT,close_in_zone=False,lookahead=96,time_mode="windows",max_hold_min=HOLD)
def window(ts):
    ny=ts.tz_convert("America/New_York"); h=ny.hour
    return "ASIA20-24" if h>=20 else "LON02-05" if 2<=h<5 else "NY07-09" if 7<=h<9 else "MID10-12"
rows=[]
for pair in ("EURUSD","GBPUSD","USDJPY"):
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True); a=b.a; pip=PIP[pair]
    mo=(a["bid_o"]+a["ask_o"])/2; mh=(a["bid_h"]+a["ask_h"])/2; ml=(a["bid_l"]+a["ask_l"])/2
    B=tp.bars_tf(a,b.t0,("4h","1h","15min")); cs=tp.find_candidates(B["4h"],B["1h"],B["15min"],P)
    for c in cs:
        e=c["entry_idx"]
        if not tp.session_ok(b.t0+e,EV,P): continue
        entry=mo[e]
        if not np.isfinite(entry): continue
        stop=c["ext"]-c["dir"]*P["stop_buf"]*c["atr"]; rd=abs(entry-stop)
        if rd<=0 or (c["dir"]==1 and stop>=entry) or (c["dir"]==-1 and stop<=entry) or rd>P["max_stop_atr"]*c["atr"]: continue
        ts=pd.Timestamp((b.t0+e)*60,unit="s",tz="UTC")
        r=dict(pair=pair,dir=c["dir"],ts=ts,win=window(ts),year=ts.year,day=str(ts.tz_convert("America/New_York").date()),risk_pips=rd/pip)
        for k in (1,2):
            r[f"same{k}"]=touch(mh,ml,e,c["dir"],entry,rd,k); r[f"opp{k}"]=touch(mh,ml,e,-c["dir"],entry,rd,k)
        rows.append(r)
df=pd.DataFrame(rows); df.to_csv(f"{ROOT}/results/family8_trades.csv",index=False)
def wr(x): 
    w=(x==1).sum(); l=(x==-1).sum(); return w/(w+l) if w+l else np.nan
out=[]; 
def report(name,d):
    s=dict(group=name,n=len(d))
    for k in (1,2):
        s[f"win{k}"]=wr(d[f"same{k}"]); s[f"opp_win{k}"]=wr(d[f"opp{k}"]); s[f"timeout{k}"]=(d[f"same{k}"]==0).mean()
        # random-direction null: coin flip per setup between same/opp outcome
        if len(d)>=20:
            sa=d[f"same{k}"].values; oa=d[f"opp{k}"].values; nul=[]
            for _ in range(1000):
                m=rng.random(len(d))<0.5; nul.append(wr(pd.Series(np.where(m,sa,oa))))
            nul=np.array(nul); s[f"null_mean{k}"]=nul.mean(); s[f"p_vs_random{k}"]=(nul>=s[f"win{k}"]).mean()
    out.append(s)
report("ALL",df)
for p in df.pair.unique(): report("pair:"+p,df[df.pair==p])
for w in df.win.unique(): report("window:"+w,df[df.win==w])
for y in sorted(df.year.unique()): report(f"year:{y}",df[df.year==y])
report("long",df[df.dir==1]); report("short",df[df.dir==-1])
res=pd.DataFrame(out); res.to_csv(f"{ROOT}/results/family8_summary.csv",index=False)
pd.set_option("display.width",250); pd.set_option("display.max_columns",30); print(res.round(3).to_string())
