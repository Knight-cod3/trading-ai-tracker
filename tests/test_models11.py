import numpy as np
from forex_study import models11 as M
def flat(n,v=100.0): x=np.full(n,v); return x.copy(),x+1,x-1,x.copy()
def test_er():
    c=np.arange(20.); assert abs(M.er(c,10)-1)<1e-9; c2=np.array([0,1,0,1,0,1,0,1,0.]); assert M.er(c2,8)==0
def test_m1_demand_zone_bounce():
    n=40; o,h,l,c=flat(n,100); atr=np.full(n,2.0)
    o[5],c[5],l[5],h[5]=101,99,98,101.5     # bearish base, zone [98,101]
    for k,v in ((6,100),(7,102),(8,104)): o[k]=c[k]=v; h[k]=v+.5; l[k]=v-.5  # departure >= 1.5*2=3 above close[5]=99
    c[8]=103
    for k in range(9,20): o[k]=c[k]=104; h[k]=104.5; l[k]=103.5
    l[15]=100.5; c[15]=102      # first return into zone
    ev=M.m1_zone_return(o,h,l,c,atr,np.ones(n,bool)); assert (15,1) in ev
def test_m2_fade_top_of_range():
    n=30; c=np.array([100,100.2,99.9,100.1,100,100.2,99.8,100.0]*3+[100,100.2,99.8,100.1,100,100.1],float)[:n]; o=c.copy(); h=c+.3; l=c-.3
    c[-1]=100.58; h[-1]=100.6
    ev=M.m2_consolidation_fade(o,h,l,c,np.ones(n,bool)); assert any(p==-1 for _,p in ev)
def test_m3_follow_through_up():
    c=np.r_[np.linspace(100,108,10),107.5]; o=np.r_[c[:-1]-.5,108.]; h=np.maximum(o,c)+.1; l=np.minimum(o,c)-.1
    ev=M.m3_follow_through(o,h,l,c,np.ones(len(c),bool)); assert (10,1) in ev
def test_m4_orb_retest_up():
    n=20; o,h,l,c=flat(n,100); h[:2]=101; l[:2]=99
    c[2]=102; h[2]=102.2; l[2]=100.5; l[3]=100.8; c[3]=100.9; h[3]=101.5; c[4]=102; h[4]=102.3; l[4]=101.5
    ev=M.m4_orb_retest(o,h,l,c,[0],12,np.ones(n,bool)); assert (4,1) in ev
def test_m5_level_retest_down():
    n=20; o,h,l,c=flat(n,100); lvl=99.0; c[:]=100
    c[3]=98; l[3]=97.8; h[3]=100; h[4]=99.2; c[4]=98.2; l[4]=98
    ev=M.m5_level_retest(o,h,l,c,[np.nan],[lvl],[0],15,np.ones(n,bool)); assert (4,-1) in ev
def test_m6_compression_breakout():
    N=700; rng=np.random.default_rng(0); c=100+np.cumsum(rng.normal(0,1,N)); o=c.copy(); h=c+1; l=c-1
    c[600:612]=c[600]; o[600:612]=c[600]; h[600:612]=c[600]+.1; l[600:612]=c[600]-.1; c[612]=c[600]+5; h[612]=c[612]+.1
    ev=M.m6_compression_breakout(o,h,l,c,np.ones(N,bool)); assert any(q==612 and d==1 for q,d in ev)
