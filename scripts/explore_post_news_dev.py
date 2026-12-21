import sys, glob, numpy as np, pandas as pd
ROOT="/home/claude/forex_research"; sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.sim import PIP
DATA="/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
ev=pd.read_csv(ROOT+"/calendar/events_tier1_utc.csv",parse_dates=["nominal_utc"]); ev=ev[(ev.series.isin(["NFP","USCPI","FOMC"]))&(ev.nominal_utc<"2024-01-01")&(ev.nominal_utc>="2020-01-01")]
print("events",ev.series.value_counts().to_dict())
rows=[]
for pair in ["EURUSD","GBPUSD","USDJPY"]:
    b=load_pair(pair,sorted(glob.glob(DATA+f"*{pair.lower()}_1m_20*.csv")),stage="development"); a=b.a; pip=PIP[pair]
    mc=(a["bid_c"]+a["ask_c"])/2/pip
    for _,e in ev.iterrows():
        m=int(e.nominal_utc.timestamp()//60)-b.t0
        if m<5 or m+130>=b.n: continue
        def g(k):
            for j in range(4):
                v=mc[m+k-j]
                if not np.isnan(v): return v
            return np.nan
        p0=g(-1); p5=g(5)
        if np.isnan(p0) or np.isnan(p5): continue
        r1=p5-p0
        rec=dict(pair=pair,series=e.series,r1=r1)
        for h in (30,60,120): 
            q=g(5+h); rec[f"c{h}"]=np.sign(r1)*(q-p5) if not np.isnan(q) else np.nan
        rows.append(rec)
d=pd.DataFrame(rows); d.to_csv("/home/claude/explore/post_news_dev.csv",index=False)
def summ(x):
    x=x.dropna(); return pd.Series(dict(n=len(x),mean=x.mean(),hit=(x>0).mean(),t=x.mean()/(x.std(ddof=1)/np.sqrt(len(x))) if len(x)>5 else np.nan))
for thr in (0,8):
    s=d[d.r1.abs()>=thr]; print(f"\n=== first-5-min move >= {thr} pips; continuation pips after entry at +5 min ===")
    print(pd.concat({h:s.groupby("pair")[h].apply(summ).unstack() for h in ("c30","c60","c120")},axis=1).round(2).to_string())
print("\nmedian |first-5-min move| by series/pair:"); print(d.assign(a=d.r1.abs()).groupby(["series","pair"]).a.median().round(1).unstack().to_string())
