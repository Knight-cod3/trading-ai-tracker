import sys, glob, numpy as np, pandas as pd
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
D=pd.read_csv("/home/claude/explore/microfade_conditions_dev.csv")
def ct(x,day):
    x=np.asarray(x,float); mu=x.mean(); s=pd.Series(x-mu).groupby(day).sum().values; return mu/(np.sqrt((s**2).sum())/len(x))
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="development"); a=b.a; pip=PIP[pair]; n=b.n
    mc=(a["bid_c"]+a["ask_c"])/2/pip; mh=(a["bid_h"]+a["ask_h"])/2/pip; ml=(a["bid_l"]+a["ask_l"])/2/pip
    valid=~np.isnan(mc); idx=np.maximum.accumulate(np.where(valid,np.arange(n),0)); f=mc[idx]; fh=np.where(valid,mh,f); fl=np.where(valid,ml,f)
    d=D[D.pair==pair].copy(); hv=d.rng.quantile(2/3)
    rules={"all":d.dist>=0,"R1_break>=1.5":d.dist>=1.5,"R2_break>=3":d.dist>=3,"R3_break>=1.5&high_vol":(d.dist>=1.5)&(d.rng>=hv),"R4_break>=3&high_vol":(d.dist>=3)&(d.rng>=hv)}
    print(f"\n##### {pair} (median spread {d.spr.median():.2f}); rows: rule | n | gross pips@30 | @60 | t60")
    for nm,m in rules.items():
        s=d[m]; print(f"  {nm:26s} n={len(s):6d}  g30={s.g30.mean():+.2f}  g60={s.g60.mean():+.2f}  t60={ct(s.g60,s.day):+.1f}")
    s=d[rules["R3_break>=1.5&high_vol"]]; ks=s.k.values; sg=np.where(s.side.values=="up_break",-1,1)   # trade direction: fade
    print("  TP/SL table for R3, 60-min limit, entry at break-bar close, GROSS pips per trade (win% in brackets):")
    for TP in (1,2,3,5):
        row=[]
        for SL in (2,3,5,8):
            tot=[];win=0
            for k,dr in zip(ks,sg):
                ent=f[k]; res=None
                for q in range(1,61):
                    fav=(fh[k+q]-ent) if dr==1 else (ent-fl[k+q]); adv=(ent-fl[k+q]) if dr==1 else (fh[k+q]-ent)
                    if adv>=SL: res=-SL;break
                    if fav>=TP: res=TP;win+=1;break
                if res is None: res=dr*(f[k+60]-ent)
                tot.append(res)
            row.append(f"SL{SL}: {np.mean(tot):+.2f} ({win/len(ks):.0%})")
        print(f"    TP {TP}:  "+" | ".join(row))
