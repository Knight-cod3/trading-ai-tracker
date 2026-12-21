import numpy as np, pandas as pd
from forex_study import trend_pullback as tp
P = dict(tp.P_DEFAULT)

def test_fractals_and_confirmation():
    h = np.array([1,2,5,3,2,4.]); l = h-0.5
    sh, sl = tp.fractals(h, l)
    assert sh[2] and not sh[0] and not sh[5]; assert sl[4]

def test_atr_simple_mean():
    h=np.array([2.,3,4,5]); l=np.array([1.,2,3,4]); c=np.array([1.5,2.5,3.5,4.5])
    a=tp.atr(h,l,c,2); assert np.isnan(a[0]) and abs(a[1]-1.25)<1e-9 and abs(a[3]-1.5)<1e-9

def test_daily_bias_uptrend():
    n=150; c=np.linspace(1,2,n)+0.05*np.sin(np.arange(n)/2); d=pd.DataFrame(dict(h=c+.02,l=c-.02,c=c))
    b=tp.daily_bias(d,100); assert b[-1]==1 and b[50]==0
    d2=pd.DataFrame(dict(h=2.-c+.02,l=2.-c-.02,c=2.-c)); assert tp.daily_bias(d2,100)[-1]==-1

def _arrs(bid_o, spread=0.0001):
    bid_o=np.array(bid_o,float); z=bid_o
    return dict(bid_o=z,bid_h=z+0.00001,bid_l=z-0.00001,bid_c=z,ask_o=z+spread,ask_h=z+spread+0.00001,ask_l=z+spread-0.00001,ask_c=z+spread)

def test_sim_trade_target_and_stop_and_filters():
    pip=0.0001; q=dict(P, markup=0.0, slippage=0.0)
    path=np.r_[np.full(10,1.1000), np.linspace(1.1000,1.1100,60)]
    a=_arrs(path); a['bid_l']=a['bid_o']-0.00001; a['ask_h']=a['ask_o']+0.00001
    # long, stop 20 pips below ext, atr tiny buffer 0
    r=tp.sim_trade(a,5,1,1.0980+0.0,0.0001,pip,dict(q,stop_buf=0.0,max_stop_atr=1000))
    assert r and r['code']==1 and abs(r['r']-2.0)<1e-6
    # stop hit: falling path
    a2=_arrs(np.r_[np.full(10,1.1),np.linspace(1.1,1.09,60)])
    r=tp.sim_trade(a2,5,1,1.0990,0.0001,pip,dict(q,stop_buf=0.0,max_stop_atr=1000)); assert r['code']==-1 and r['r']<=-1.0
    # skip when risk too large
    assert tp.sim_trade(a,5,1,1.0,0.0001,pip,dict(q,stop_buf=0.0)) is None

def test_markup_reduces_r():
    pip=0.0001; a=_arrs(np.r_[np.full(10,1.1),np.linspace(1.1,1.11,60)])
    q0=dict(P,markup=0.0,slippage=0.0,stop_buf=0.0,max_stop_atr=1e3); q1=dict(q0,markup=0.7,slippage=0.2)
    r0=tp.sim_trade(a,5,1,1.098,1e-4,pip,q0); r1=tp.sim_trade(a,5,1,1.098,1e-4,pip,q1)
    assert r1['risk_pips']>r0['risk_pips']   # costs widen risk; target is 2R of that risk

def test_same_minute_is_loss():
    pip=0.0001; q=dict(P,markup=0.0,slippage=0.0,stop_buf=0.0,max_stop_atr=1e3)
    a=_arrs(np.full(30,1.1)); a['bid_h'][8]=1.2; a['bid_l'][8]=1.0
    r=tp.sim_trade(a,5,1,1.099,1e-4,pip,q); assert r['code']==2 and r['r']<=-1

def test_session_filters():
    # Tue 2026-03-03 10:00 UTC = 10:00 London (GMT) -> ok ; 03:00 UTC -> off ; Fri 18:00 UTC (13:00 NY) off
    f=lambda s:int(pd.Timestamp(s,tz="UTC").timestamp()//60)
    ev=np.array([f("2026-03-03 14:00")])
    assert tp.session_ok(f("2026-03-03 10:00"),ev,P)
    assert not tp.session_ok(f("2026-03-03 03:00"),ev,P)
    assert tp.session_ok(f("2026-03-06 15:00"),ev,P)   # Fri 10:00 NY allowed
    assert not tp.session_ok(f("2026-03-06 17:00"),ev,P)  # outside London window (Friday-noon rule is redundant with it)
    assert not tp.session_ok(f("2026-03-07 10:00"),ev,P)  # Saturday
    assert not tp.session_ok(f("2026-03-03 14:10"),ev,P)
    assert tp.session_ok(f("2026-03-03 14:40"),ev,P)

def test_legs_and_candidate_long():
    # H4 bars: swing low, rally 3 ATR, swing high, pullback into zone
    lows=[10,10.2,9,10.5,12,14,16,15.5,14.5,13.6]; highs=[10.8,11,10,12,14,16,17,16.5,15.2,14.4]
    n=len(highs); base=100
    h4=pd.DataFrame(dict(s=np.arange(n)*240+base,e=np.arange(n)*240+base+239,o=np.array(lows)+.3,h=highs,l=lows,c=np.array(lows)+.6))
    q=dict(P,atr_n=3,leg_atr=2.0); legs=tp.find_legs(h4,q); assert any(g['dir']==1 for g in legs)
