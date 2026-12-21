import os, numpy as np, pandas as pd
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def test_extension_sane():
    ext=pd.read_csv(os.path.join(R,"calendar","events_2027_extension.csv"))
    assert len(ext)>=50
    live=np.load(os.path.join(R,"calendar","events_tier1_live.npy"))
    old=np.load(os.path.join(R,"calendar","events_tier1_epoch_min.npy"))
    assert len(live)>len(old) and (np.diff(live)>0).all()
    end=pd.Timestamp(int(live.max())*60,unit="s",tz="UTC")
    assert end>=pd.Timestamp("2027-12-01",tz="UTC")
