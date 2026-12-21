"""Library check (NOT evidence): (1) live detectors + live scoring reproduce the research builders' events on sampled days; (2) causality: each signal is absent just BEFORE its
decision time and present just AFTER, using only data known at that moment."""
import sys, os, glob, random, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import datetime, timedelta, timezone, date
from forex_phase5.library import detect_all, score_signal, LIB, P8
from forex_phase5 import load_live
from forex_study import family10 as F10, family11 as F11, family13 as F13, trend_pullback as tp, models10 as M10
from forex_study.sim import PIP
D="/mnt/user-data/attachments/*/*{pair}_1m_20*.csv"; PAIRS=("EURUSD","GBPUSD","USDJPY"); EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy")
step=int(sys.argv[1]) if len(sys.argv)>1 else 9; A=date(2026,1,3); Z=date(2026,12,10)
days=[A+timedelta(days=k) for k in range(0,(Z-A).days,step)]; dset=set(days)
bars={p:load_live(p,sorted(glob.glob(D.format(pair=p.lower()))),keep_days=None) for p in PAIRS}; END=datetime(2026,12,11,23,0,tzinfo=timezone.utc)
# ---- live side
live=[]
for d in days:
    as_of=datetime(d.year,d.month,d.day,5,0,tzinfo=timezone.utc)+timedelta(days=1)
    for s in detect_all(bars,as_of,EV,days_back=1):
        nd=s["decision_utc"].astimezone(__import__("zoneinfo").ZoneInfo("America/New_York")).date()
        if s["rule"] in ("fix_reversal","fix15"): nd=s["decision_utc"].date()
        if nd not in dset: continue
        sc=score_signal(bars[s["pair"]],s,END)
        if sc is None or sc["hit"] is None: continue
        s["day"]=nd; s["hit"]=sc["hit"]; s["y"]=(1 if s["direction"]=="up" else -1)*(1 if sc["hit"] else -1); live.append(s)
L=pd.DataFrame([dict(rule=s["rule"],pair=s["pair"],day=s["day"],dir=1 if s["direction"]=="up" else -1,y=s["y"]) for s in live]).drop_duplicates()
# ---- research side
R=[]; d0,d1=A,Z
for p in PAIRS:
    b=bars[p]
    r10=F10.build(b,p,d0,d1); m={"A1":"A1_london_home_hours","A2":"A2_asia_home_hours","B":"B_round_number","D":"D_donchian","C":"fix_reversal"}
    r10["rule"]=r10.model.map(m); R.append(r10[["rule","pair","day","pred","y"]])
    r11=F11.build(b,p,EV,d0,d1); nm={"M1":"M1_zone_return","M2":"M2_consolidation_fade","M3":"M3_follow_through","M4":"M4_orb_retest","M5":"M5_level_retest","M6":"M6_compression_breakout"}
    r11["rule"]=r11.model.map(nm); R.append(r11[["rule","pair","day","pred","y"]])
    r13=F13.build_h1(b,p,d0,d1); r13["rule"]="reversal_1500"; R.append(r13[["rule","pair","day","pred","y"]])
    mo=(b.a["bid_o"]+b.a["ask_o"])/2/PIP[p]; rows=[]
    for d in [A+timedelta(days=k) for k in range((Z-A).days+1)]:
        u=M10.london_fix_utc(d)
        from forex_study.panel import _is_open_ny
        if u.weekday()<5 and _is_open_ny(u):
            i=b.index_of(u)
            if i>=3000 and i+31<b.n:
                x0,x1,x2=mo[i-15],mo[i],mo[i+15]
                if not np.isnan([x0,x1,x2]).any() and abs(x1-x0)>=3 and abs(x2-x1)>=1: rows.append(dict(rule="fix15",pair=p,day=d,pred=-int(np.sign(x1-x0)),y=int(np.sign(x2-x1))))
    R.append(pd.DataFrame(rows))
R=pd.concat(R); R["day"]=pd.to_datetime(R.day).dt.date; R=R[R.day.isin(dset)].rename(columns={"pred":"dir"}); R["y"]=R.y.astype(int)
Lk=L.assign(key=lambda x: x.rule+"|"+x.pair+"|"+x.day.astype(str)+"|"+x.dir.astype(str)+"|"+x.y.astype(str)); Rk=R.assign(key=lambda x: x.rule+"|"+x.pair+"|"+x.day.astype(str)+"|"+x.dir.astype(str)+"|"+x.y.astype(str))
print(f"sample days: {len(days)}")
rep=[]
for rule in sorted(set(Lk.rule)|set(Rk.rule)):
    a=set(Lk[Lk.rule==rule].key); b_=set(Rk[Rk.rule==rule].key); rep.append((rule,len(b_),len(a),len(a&b_),len(a-b_),len(b_-a)))
    for k in sorted(a-b_): print('   only_live:',k)
print(pd.DataFrame(rep,columns=["rule","research","live","matched","only_live","only_research"]).to_string(index=False))
# F9 / F8 are not importable builders; compare structure counts only

# ---- F9 and F8 research reproductions (copied from the locked run scripts)
from forex_study.sim import local_to_utc_minute
from forex_study.panel import _is_open_ny as _open
def last_done(b,u): return int(np.searchsorted(b.e.values,u,side="left"))-1
R9=[]; R8=[]
for p in PAIRS:
    bs=bars[p]; a=bs.a; pip=PIP[p]; B=tp.bars_tf(a,bs.t0,("1D","4h")); sh,sl=tp.fractals(B["4h"].h.values,B["4h"].l.values)
    d1h,d1l=B["1D"].h.values,B["1D"].l.values; h4h,h4l=B["4h"].h.values,B["4h"].l.values; mo=(a["bid_o"]+a["ask_o"])/2; mc=(a["bid_c"]+a["ask_c"])/2
    for d in days:
        u=local_to_utc_minute(d,"20:00")
        if u is None or not _open(u): continue
        i=bs.index_of(u)
        if i<3000 or i+240>=bs.n or np.isnan(mo[i]) or np.isnan(mc[i+239]): continue
        p0=mo[i]; net=(mc[i+239]-p0)/pip
        if abs(net)<5: continue
        levs={}; j=last_done(B["1D"],i)
        if j>=1: levs["F9_D1_away"]=(d1h[j],d1l[j])
        k=last_done(B["4h"],i); ih=np.flatnonzero(sh[:k]); il=np.flatnonzero(sl[:k])
        if k>=30 and len(ih) and len(il): levs["F9_H4_away"]=(h4h[ih[-1]],h4l[il[-1]])
        for nm,(H,Lw) in levs.items():
            up=H-p0 if H>p0 else np.inf; dn=p0-Lw if Lw<p0 else np.inf
            if np.isfinite(up) and np.isfinite(dn): R9.append(dict(rule=nm,pair=p,day=d,dir=-1 if up<dn else 1,y=1 if net>0 else -1))
    # F8: candidates on full data, same filters as run_family8_direction.py
    mh=(a["bid_h"]+a["ask_h"])/2; ml=(a["bid_l"]+a["ask_l"])/2; B8=tp.bars_tf(a,bs.t0,("4h","1h","15min")); cs=tp.find_candidates(B8["4h"],B8["1h"],B8["15min"],P8)
    for cnd in cs:
        e=cnd["entry_idx"]
        if not tp.session_ok(bs.t0+e,EV,P8): continue
        entry=mo[e]
        if not np.isfinite(entry): continue
        stop=cnd["ext"]-cnd["dir"]*P8["stop_buf"]*cnd["atr"]; rd=abs(entry-stop)
        if rd<=0 or (cnd["dir"]==1 and stop>=entry) or (cnd["dir"]==-1 and stop<=entry) or rd>P8["max_stop_atr"]*cnd["atr"]: continue
        day=pd.Timestamp((bs.t0+e)*60,unit="s",tz="UTC").tz_convert("America/New_York").date()
        if day not in dset: continue
        end=min(len(mh),e+480); h_=mh[e:end]; l_=ml[e:end]; dd=cnd["dir"]
        ht=np.flatnonzero(h_>=entry+rd) if dd==1 else np.flatnonzero(l_<=entry-rd); hs=np.flatnonzero(l_<=entry-rd) if dd==1 else np.flatnonzero(h_>=entry+rd)
        ft=ht[0] if len(ht) else 10**9; fs=hs[0] if len(hs) else 10**9
        if ft==10**9 and fs==10**9: continue
        R8.append(dict(rule="F8_trend_pullback_1R",pair=p,day=day,dir=dd,y=dd if ft<fs else -dd))
RR=pd.DataFrame(R9+R8)
for rule in ("F9_D1_away","F9_H4_away","F8_trend_pullback_1R"):
    a=set(Lk[Lk.rule==rule].key); b_=set(RR[RR.rule==rule].assign(key=lambda x: x.rule+"|"+x.pair+"|"+x.day.astype(str)+"|"+x.dir.astype(str)+"|"+x.y.astype(str)).key)
    print(f"{rule}: research {len(b_)} live {len(a)} matched {len(a&b_)} only_live {len(a-b_)} only_research {len(b_-a)}")
# ---- causality
random.seed(7); samp=random.sample(live,min(60,len(live))); bad=[]
for s in samp:
    t=s["decision_utc"]; after=detect_all({s["pair"]:bars[s["pair"]]},t+timedelta(seconds=61),EV,days_back=1,only={s["rule"]}); before=detect_all({s["pair"]:bars[s["pair"]]},t-timedelta(seconds=61),EV,days_back=1,only={s["rule"]})
    key=lambda z:(z["rule"],z["decision_utc"],z["direction"])
    if key(s) not in {key(z) for z in after}: bad.append(("missing_after",s["rule"],s["pair"],str(t)))
    if key(s) in {key(z) for z in before}: bad.append(("present_before",s["rule"],s["pair"],str(t)))
print(f"causality: {len(samp)} signals sampled, problems: {len(bad)}"); [print("  ",x) for x in bad[:15]]
