"""POST-HOC robustness checks for Family 13 H1 (15:00 NY reversal). Exploratory, not pre-registered."""
import sys, glob, numpy as np, pandas as pd; sys.path.insert(0,'.')
from forex_study.bars import load_pair
from forex_study.sim import PIP
D="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"; R=[]
for p in ("EURUSD","GBPUSD","USDJPY"):
    b=load_pair(p,sorted(glob.glob(D+f"*{p.lower()}_1m_20*.csv")),stage="holdout",unlock_holdout=True); a=b.a; pip=PIP[p]; n=b.n
    bo,ao=a["bid_o"]/pip,a["ask_o"]/pip; mo=(bo+ao)/2
    t=pd.to_datetime((b.t0+np.arange(n))*60,unit="s",utc=True).tz_convert("America/New_York")
    idx=np.flatnonzero((t.hour.values==15)&(t.minute.values==0)&(t.weekday.values<5)&(np.arange(n)>=3000)&(np.arange(n)+32<n))
    ok=~(np.isnan(mo[idx])|np.isnan(mo[idx-30])|np.isnan(mo[idx+31])|np.isnan(bo[idx+30])|np.isnan(ao[idx+30])); idx=idx[ok]
    df=pd.DataFrame(dict(pair=p,i=idx,day=t.date[idx],mv=mo[idx]-mo[idx-30],spread=(ao[idx]-bo[idx])))
    df["scale"]=df.mv.abs().shift(1).rolling(40,min_periods=20).mean(); df=df.dropna(); df=df[df.mv.abs()>=1.5*df.scale]
    i=df.i.values; call=-np.sign(df.mv.values)
    df["fw_mid"]=mo[i+30]-mo[i]; df["fw_mid_gap1"]=mo[i+31]-mo[i+1]
    # executable: buy at ask(t) and sell at bid(t+30) if call up; sell at bid(t) and buy back at ask(t+30) if call down
    df["net_exec"]=np.where(call>0,bo[i+30]-ao[i],bo[i]-ao[i+30]); df["call"]=call; R.append(df)
X=pd.concat(R); X["gross"]=X.call*X.fw_mid
print("events",len(X))
print("hit (mid, 30m after) :",round(((np.sign(X.fw_mid)==X.call)[X.fw_mid!=0]).mean(),4))
print("hit (1-min gap)      :",round(((np.sign(X.fw_mid_gap1)==X.call)[X.fw_mid_gap1!=0]).mean(),4))
print("mean gross pips/trade (mid):",round(X.gross.mean(),3),"| median spread at 15:00 (pips):",round(X.spread.median(),2),"| mean spread:",round(X.spread.mean(),2))
print("mean NET pips/trade at executable bid/ask, 30-minute hold, zero markup:",round(X.net_exec.mean(),3),"| share of trades positive:",round((X.net_exec>0).mean(),3))
print("by pair gross:",X.groupby("pair").gross.mean().round(3).to_dict(),"| net:",X.groupby("pair").net_exec.mean().round(3).to_dict())
print("typical |pre-move| pips (median):",round(X.mv.abs().median(),1))
