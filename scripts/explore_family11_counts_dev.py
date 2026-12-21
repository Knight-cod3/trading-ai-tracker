"""COUNTS ONLY of Family 11 events on development data."""
import sys, glob, numpy as np, pandas as pd; sys.path.insert(0,'.')
from datetime import date
from forex_study.bars import load_pair
from forex_study.family11 import build
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; EV=np.load("calendar/events_tier1_epoch_min.npy"); T=[]
for p in ("EURUSD","GBPUSD","USDJPY"):
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="development"); T.append(build(b,p,EV,date(2020,1,1),date(2023,12,31)))
X=pd.concat(T); print(X.groupby(["model","pair"]).size().unstack(fill_value=0))
