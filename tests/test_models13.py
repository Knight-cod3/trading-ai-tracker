import numpy as np
from forex_study.models13 import zone_return_variant
from forex_study import models11 as M
def series():
    n=40; x=np.full(n,100.0); o,c=x.copy(),x.copy(); h,l=x+1,x-1; atr=np.full(n,2.0)
    o[5],c[5],l[5],h[5]=101,99,98,101.5
    for k,v in ((6,100),(7,102),(8,104)): o[k]=c[k]=v; h[k]=v+.5; l[k]=v-.5
    c[8]=103
    for k in range(9,20): o[k]=c[k]=104; h[k]=104.5; l[k]=103.5
    l[15]=100.5; c[15]=102
    return o,h,l,c,atr
def test_variant_matches_original_at_defaults():
    o,h,l,c,atr=series(); ok=np.ones(len(c),bool); a=M.m1_zone_return(o,h,l,c,atr,ok); b=[(k,p) for k,p,_ in zone_return_variant(o,h,l,c,atr,ok)]; assert a==b
def test_size_and_speed_filters():
    o,h,l,c,atr=series(); ok=np.ones(len(c),bool)
    ev=zone_return_variant(o,h,l,c,atr,ok); assert ev and abs(ev[0][2]-2.0)<1e-9          # (103-99)/2
    assert zone_return_variant(o,h,l,c,atr,ok,dep=3.0)==[]                                  # departure only 2 ATR
    assert zone_return_variant(o,h,l,c,atr,ok,dep=1.5,nb=1)==[]                              # not fast: bar 6 only moves +1
