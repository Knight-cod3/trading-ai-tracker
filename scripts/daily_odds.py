"""Daily window odds sheet. Usage: python3 daily_odds.py --date 2026-12-11 [--data "/path/*_1m_20*.csv"] [--out sheet.md]
Needs 1-minute bid/ask CSVs (Dukascopy format: time,bid_o..ask_c; UTC) for EURUSD, GBPUSD, USDJPY up to the moment BEFORE the window you care about.
Move-SIZE forecast only. It makes no direction claim."""
import sys, os, glob, argparse, pickle, warnings, numpy as np, pandas as pd
from datetime import date, datetime
warnings.filterwarnings("ignore")
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from forex_study.bars import load_pair
from forex_study.forecast import *
ap=argparse.ArgumentParser(); ap.add_argument("--date",required=True,help="New York date YYYY-MM-DD"); ap.add_argument("--data",default="/mnt/user-data/attachments/*/*{pair}_1m_20*.csv"); ap.add_argument("--out",default=None); a=ap.parse_args()
d=datetime.strptime(a.date,"%Y-%m-%d").date(); EV=np.load(ROOT+"/calendar/events_tier1_epoch_min.npy"); art=pickle.load(open(ROOT+"/models/forecast_v1.pkl","rb")); F=art["features"]
recent=pd.read_csv(ROOT+"/models/odds_recent_holdout_2025-07_to_2026-12.csv")
if len(EV) and d>date(2026,12,31): print("WARNING: calendar file ends 2026; news flags missing after that.")
lines=[f"# Window odds sheet for {d} (New York time)","","Move-size forecast only. No direction call is made: up and down are about equally likely in every tier.",""]
rows=[]
for p in PAIRS:
    paths=sorted(glob.glob(a.data.format(pair=p.lower())))
    if not paths: sys.exit(f"no data files found for {p}")
    b=load_pair(p,paths,stage="holdout",unlock_holdout=True)
    X=build_features(b,p,EV,date.fromordinal(d.toordinal()-90),d,live_date=d); X=X[X.d==d] if len(X) else X
    for r in X.itertuples():
        w=art["windows"][r.win]; pv=float(w["model"].predict_proba(pd.DataFrame([r._asdict()])[F])[:,1][0])
        tier="quiet" if pv<=w["q_quiet"] else ("big" if pv>=w["q_big"] else "normal")
        fz=art["odds"][(art["odds"].win==r.win)&(art["odds"].pair==p)&(art["odds"].tier==tier)].iloc[0]
        rc=recent[(recent.win==r.win)&(recent.pair==p)&(recent.tier==tier)].iloc[0]
        rows.append(dict(window=r.win,pair=p,forecast=tier,p_bigger_than_usual=round(pv,2),typical_range_pips=round(r.scale,1),
            up20_frozen=fz.P_up20,down20_frozen=fz.P_down20,inside_frozen=fz.P_inside20,up20_recent=rc.up20,down20_recent=rc.down20,inside_recent=rc.inside))
S=pd.DataFrame(rows)
if S.empty: lines.append("No windows could be forecast: the data files end before the window opens or are missing history.")
else:
    S=S.round(2); lines.append("| Window | Pair | Forecast | Chance bigger than usual | Typical range (pips) | Up 20+ | Down 20+ | Inside ±20 |"); lines.append("|---|---|---|---|---|---|---|---|")
    for r in S.itertuples(): lines.append(f"| {r.window} | {r.pair} | {r.forecast} | {r.p_bigger_than_usual:.0%} | {r.typical_range_pips} | {r.up20_frozen:.0%} / {r.up20_recent:.0%} | {r.down20_frozen:.0%} / {r.down20_recent:.0%} | {r.inside_frozen:.0%} / {r.inside_recent:.0%} |")
    lines+=["","Odds columns show 'long-run table (2022 to mid-2025) / recent period (Jul 2025 to Dec 2026)'. In the recent period big moves were rarer than the long-run table says (about 10 points more days stayed inside ±20 pips), so treat the recent column as the better guide and the forecast tier as a relative signal."]
br=ROOT+"/results/base_rates_10_25_50.csv"
if os.path.exists(br):
    B=pd.read_csv(br); B=B[B.period=="2020-2026"]
    lines+=["","## Pip-reach base rates (goal tiers 5 / 10 / 25 / 50 pips), 2020 to Dec 2026, either direction","","How often the window ends 5+/10+/25+/50+ pips from its start ('end'), and how often price got that far at any point ('touch'). No direction claim.","","| Window | Pair | End 5+ | End 10+ | End 25+ | End 50+ | Touch 5+ | Touch 10+ | Touch 25+ | Touch 50+ |","|---|---|---|---|---|---|---|---|---|---|"]
    for r in B.itertuples(): lines.append(f"| {r.window} | {r.pair} | {r.net5:.0%} | {r.net10:.0%} | {r.net25:.0%} | {r.net50:.0%} | {r.touch5:.0%} | {r.touch10:.0%} | {r.touch25:.0%} | {r.touch50:.0%} |")
    lines.append("By volatility regime (quiet/normal/busy by the prior 20 days): results/base_rates_10_25_50.md. A BIG forecast should line up with the 'busy' rows.")
lines+=["","## Reversal tilt (small, not a forecast of direction for the window)","- London 4 PM fix (11:00 NY, except 12:00 NY for a few weeks each March and late Oct-early Nov when US and UK clocks differ; fix_tilt_now.py gives the exact time): if price has moved 3+ pips in the 15-30 minutes before the fix, the next 15-30 minutes reverse that move about 53% of the time (2020-2026, all three pairs; a 15-minute version scored 53.2% on 2024-2026, but 2025 alone was 46%). Larger pre-fix moves (6+ pips) lean 54-55%.","- Other times of day: after an unusually large 30-minute move the reversal rate was 54% in 2020-23 and only 51% in 2024-26, so no tilt is shown.","- This is a small tilt, not a signal on its own. Not yet confirmed on data after 11 Dec 2026; run fix_reversal_forward_check.py once new data exists."]
txt="\n".join(lines); print(txt)
if a.out: open(a.out,"w").write(txt+"\n")
