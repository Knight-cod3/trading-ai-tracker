"""DEMO ONLY (not evidence): one prediction -> outcome through the Phase 2 ledger, replayed on real 2026-12-10 data with an injected clock."""
import sys, os, glob, numpy as np; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime, timezone, timedelta
from forex_phase2 import ResearchStore
from forex_study.bars import load_pair
from forex_study.sim import PIP
from forex_study import models10 as M
D="/mnt/user-data/attachments/*/*{pair}_1m_20*.csv"; u=M.london_fix_utc(datetime(2026,12,10).date()); pip=PIP["EURUSD"]
b=load_pair("EURUSD",sorted(glob.glob(D.format(pair="eurusd"))),stage="holdout",unlock_holdout=True); i=b.index_of(u)
mid=lambda k:(b.a[k+"_o"]+b.a[k+"_c"])/2 if False else None
mo=(b.a["bid_o"]+b.a["ask_o"])/2; mh=(b.a["bid_h"]+b.a["ask_h"])/2; ml=(b.a["bid_l"]+b.a["ask_l"])/2; mc=(b.a["bid_c"]+b.a["ask_c"])/2
move=(mo[i]-mo[i-15])/pip; ref=mo[i]; call="up" if move<0 else "down"; s=1 if call=="up" else -1
clk=[u+timedelta(seconds=5)]; S=ResearchStore("demo_forex_phase2.db",clock=lambda:clk[0])
S.save_hypothesis(dict(hyp_id="H-DEMO",version=1,type="systematic",statement="fix reversal (demo)",conditions={"move_pips":">=3"},target_rule="+10 pips before -10 pips, 30 min",invalidation_rule="-10 pips",
     status="PROVISIONAL",evidence={"sample_n":3852,"out_of_sample_n":1356,"expectancy_after_costs":{"value":None,"ci_95":None}},modification_log=[]))
S.save_prediction(dict(prediction_id="P-DEMO-1",hyp_id="H-DEMO",hyp_version=1,timestamp_utc=u.isoformat().replace("+00:00","Z"),instrument="EURUSD",direction=call,horizon_minutes=30,stated_probability=0.53,
     expected_counterfactual={"type":"target_before_invalidation","reference_price":ref,"target_level":ref+s*10*pip,"invalidation_level":ref-s*10*pip},
     falsifiers_i_expect_to_see_if_wrong=["price extends the pre-fix move by 10 pips"],acted_on=False,reason_not_acted="demo / shadow"))
clk[0]=u+timedelta(minutes=31); sl=slice(i,i+30)
print("prediction:",call,"pre-fix 15m move",round(move,1),"pips"); print(S.record_outcome("P-DEMO-1",dict(high=mh[sl],low=ml[sl],close=mc[sl]),pip))
print("integrity:",S.verify_integrity() or "ok")
