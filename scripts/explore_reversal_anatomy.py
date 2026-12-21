"""EXPLORATORY: where does the short-horizon reversal live? Cells fixed in advance: NY clock hour x period, move-size bucket, year.
Explore on 2020-2023; the SAME cells are then read on 2024-2026 as an out-of-sample check (no cell is chosen using 2024+)."""
import sys, glob, numpy as np, pandas as pd; sys.path.insert(0,'.')
from forex_study.bars import load_pair
from forex_study.sim import PIP
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; R=[]
for p in ("EURUSD","GBPUSD","USDJPY"):
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True); pip=PIP[p]
    mo=(b.a["bid_o"]+b.a["ask_o"])/2/pip; n=b.n; t=pd.to_datetime((b.t0+np.arange(n))*60,unit="s",utc=True).tz_convert("America/New_York")
    idx=np.flatnonzero((t.minute.values==0)&(t.weekday.values<5)&(np.arange(n)>=3000)&(np.arange(n)+31<n))
    idx=idx[~np.isnan(mo[idx])&~np.isnan(mo[idx-30])&~np.isnan(mo[idx+30])]
    df=pd.DataFrame(dict(pair=p,hour=t.hour.values[idx],date=t.date[idx],mv=mo[idx]-mo[idx-30],fw=mo[idx+30]-mo[idx]))
    df["absmv"]=df.mv.abs(); df["scale"]=df.groupby("hour").absmv.transform(lambda s:s.shift(1).rolling(40,min_periods=20).mean()); R.append(df)
X=pd.concat(R); X=X.dropna(); X["z"]=X.absmv/X.scale; X["year"]=pd.to_datetime(X.date).dt.year; X["per"]=np.where(X.year<=2023,"explore 2020-23","check 2024-26")
X=X[(X.z>=1.5)&(X.fw!=0)]; X["rev"]=(-np.sign(X.mv)==np.sign(X.fw)).astype(float)
print("overall (z>=1.5):",X.groupby("per").rev.agg(["mean","size"]).round(3).to_dict("index"))
H=X.pivot_table(index="hour",columns="per",values="rev",aggfunc=["mean","size"]).round(3); print("\nby NY hour:"); print(H.to_string())
X["zb"]=pd.cut(X.z,[1.5,2,3,5,100]); print("\nby move size (multiples of typical):"); print(X.pivot_table(index="zb",columns="per",values="rev",aggfunc=["mean","size"]).round(3).to_string())
print("\nby year:"); print(X.groupby("year").rev.agg(["mean","size"]).round(3).to_string())
print("\nby pair:"); print(X.pivot_table(index="pair",columns="per",values="rev",aggfunc="mean").round(3).to_string())
