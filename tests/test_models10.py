import numpy as np
from datetime import date
from forex_study import models10 as M
def test_fix_time_dst():
    assert M.london_fix_utc(date(2026,1,15)).hour==16 and M.london_fix_utc(date(2026,7,15)).hour==15
def test_net_move():
    o=np.arange(10.);c=np.arange(10.)+0.5; assert M.net_move(o,c,2,3)==c[4]-o[2]; assert np.isnan(M.net_move(o,c,8,5))
def test_donchian():
    n=40; c=np.r_[np.full(30,1.0),np.linspace(1,2,10)]; h=c+.01; l=c-.01
    assert M.donchian_dir(h,l,c,39)==1
    c2=np.r_[np.full(30,1.0),np.linspace(1,0,10)]; assert M.donchian_dir(c2+.01,c2-.01,c2,39)==-1
    assert M.donchian_dir(np.full(40,1.01),np.full(40,.99),np.full(40,1.0),39)==0
def test_round_touch():
    mc=np.r_[np.full(5,0.40),np.full(20,0.60)]; mh=mc+0.01; ml=mc-0.01
    mh[10]=0.505; mc[10]=0.50  # up-cross of 0.50 from 0.40? previous close 0.40 -> up_lvl 0.5
    r=M.first_round_touch(mh,ml,mc,0,24,0.5); assert r and r[2]==1 and r[1]==0.5 and r[0]<=10
    mc2=np.full(25,0.45); assert M.first_round_touch(mc2+.001,mc2-.001,mc2,0,24,0.5) is None
