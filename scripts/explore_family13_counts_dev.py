"""COUNTS ONLY of Family 13 events on development data (2020-2023); no hit rates."""
import sys, glob, numpy as np, pandas as pd; sys.path.insert(0,'.')
from datetime import date
from forex_study.bars import load_pair
from forex_study.family13 import build_h1, fix_events, zone_events
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; EV=np.load("calendar/events_tier1_epoch_min.npy"); h1=[];f6=[];f3=[];z=[]
for p in ("EURUSD","GBPUSD","USDJPY"):
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="development")
    h1.append(build_h1(b,p,date(2020,1,1),date(2023,12,31))); f=fix_events(b,p,date(2020,1,1),date(2023,12,31)); f3.append(f); f6.append(f[f.mv.abs()>=6]); z.append(zone_events(b,p,EV,date(2020,1,1),date(2023,12,31)))
print("H1 events (2020-23):",len(pd.concat(h1))); print("fix events >=3 pips:",len(pd.concat(f3)),"| >=6 pips:",len(pd.concat(f6)))
Z=pd.concat(z); print("zone groups:",Z.groupby("group").size().to_dict())
