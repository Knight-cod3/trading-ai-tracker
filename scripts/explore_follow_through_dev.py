import sys, glob, numpy as np
from datetime import date, timedelta
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP, local_to_utc_minute
from forex_study.panel import _is_open_ny
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
W={"ASIAN_20-00":(20,240),"LONDON_02-05":(2,180),"NY_07-09":(7,120),"LCLOSE_10-12":(10,120),"MIDMORN_09-10":(9,60)}
COST={"EURUSD":0.6+0.7,"GBPUSD":1.0+0.7,"USDJPY":0.6+0.7}  # approx median spread + 0.7 markup, round trip, pips (descriptive)
rng=np.random.default_rng(1)
for pair in COST:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="development"); pip=PIP[pair]
    mc=(b.a["bid_c"]+b.a["ask_c"])/2/pip
    for name,(h,L) in W.items():
        v=[]; d=date(2020,1,1)
        while d<=date(2023,12,31):
            u=local_to_utc_minute(d,f"{h:02d}:00"); d+=timedelta(days=1)
            if u is None or not _is_open_ny(u): continue
            i=b.index_of(u)
            if i<0 or i+L>b.n: continue
            k=L//2; o,m,e=mc[i],mc[i+k],mc[i+L-1]
            if np.isnan([o,m,e]).any(): continue
            r1,r2=m-o,e-m
            if abs(r1)<3: continue
            v.append(np.sign(r1)*r2)
        v=np.array(v); net=v-COST[pair]
        # block bootstrap not needed for descriptive CI; naive SE
        print(f"{pair} {name:14s} n={len(v):4d} gross continuation pips/trade {v.mean():+.2f} (se {v.std()/np.sqrt(len(v)):.2f}) | net of ~{COST[pair]:.1f} cost {net.mean():+.2f}")
