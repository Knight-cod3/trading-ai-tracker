"""Phase 6 validation report + nightly review from the live scorebook. Writes phase6_validation_report.md. Run nightly (after the last tick of the day).
python3 scripts/phase6_report.py [--as-of ISO]"""
import sys, os, argparse, numpy as np, pandas as pd
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import datetime, timezone
from forex_phase5.runner import ScoreBook
from forex_phase5.library import LIB
from forex_phase5.monitors import page_hinkley
from forex_phase6 import evaluate_rule, reality_check, nightly_review, StageLedger, KillSwitch, OverrideLog
ap=argparse.ArgumentParser(); ap.add_argument("--as-of",default=None); ap.add_argument("--scores",default="forex_phase5_scores.jsonl"); a=ap.parse_args()
as_of=datetime.fromisoformat(a.as_of.replace("Z","+00:00")) if a.as_of else datetime.now(timezone.utc)
SB=ScoreBook(os.path.join(ROOT,a.scores)); rows=[r for r in SB.rows() if r.get("book","paper")=="paper"]
SL=StageLedger(os.path.join(ROOT,"phase6_stages.jsonl")); OL=OverrideLog(os.path.join(ROOT,"phase6_overrides.jsonl")); KS=KillSwitch(os.path.join(ROOT,"HALT"),os.path.join(ROOT,"phase6_killswitch.jsonl"))
for r in LIB:
    if SL.state(r)[0] is None: SL.register(r)
ser={r:pd.Series([x["hit"]-0.5 for x in rows if x["rule"]==r and x["official"] and x["hit"] is not None],index=[x["decision_utc"][:10] for x in rows if x["rule"]==r and x["official"] and x["hit"] is not None]) for r in LIB}
rc=reality_check(ser); G={}; ST={}
for name,r in LIB.items():
    rr=[x for x in rows if x["rule"]==name]; h=[x["hit"] for x in sorted(rr,key=lambda z:z["decision_utc"]) if x["official"] and x["hit"] is not None]
    alarm=page_hinkley(h,r.claimed)["alarm"] if r.tier=="promising" else False
    G[name]=evaluate_rule(rr,r.claimed,rc["p"],alarm)
    n=len(h); k=sum(h); from forex_phase5.monitors import wilson; lo,hi=wilson(k,n)
    ST[name]=dict(label=r.label,n=n,rate=(k/n if n else 0),ci=(lo,hi),claimed=r.claimed,ph=dict(alarm=alarm))
L=["# Phase 6 validation report",f"As of {as_of:%Y-%m-%d %H:%M UTC} · scored paper-book events: {len(rows)}","",
   f"Reality check across tracked rules: " + (f"p={rc['p']:.3f} (best rule {rc['best']}, {rc['best_n']} events)" if rc["p"] is not None else "not available yet (no rule has 30 scored events)"),
   f"Eligible for human review: {[k for k,g in G.items() if g['all_pass']] or 'none'}","","## Gate results"]
for k,g in G.items():
    L.append(f"### {LIB[k].label}  [{SL.state(k)[0]}]"); L+= [f"- {'PASS' if x['passed'] else 'fail'} · {x['gate']}: {x['detail']}" for x in g["gates"]]; L.append("")
integ=SB.verify()+SL.verify()+OL.verify()+KS.log.verify()
open(os.path.join(ROOT,"phase6_validation_report.md"),"w").write("\n".join(L)+"\n")
open(os.path.join(ROOT,"phase6_nightly_review.md"),"w").write(nightly_review(rows,ST,G,integ,as_of,KS.halted(),OL.rows()))
print("report written | eligible:",[k for k,g in G.items() if g["all_pass"]] or "none","| integrity:",integ or "ok")
