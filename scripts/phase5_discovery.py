"""Discovery lane runner. Examples:
  python3 scripts/phase5_discovery.py --data "/path/*{pair}_1m_*.csv" --mode forward                 # scheduled (e.g. weekly): data from the freeze date on
  python3 scripts/phase5_discovery.py --data "..." --mode history --from 2020-01-01 --to 2023-12-31   # exploration only
Leads are written to the Phase 4 idea queue as proposed_by='analysis' and wait for a human."""
import sys, os, glob, argparse, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import date, datetime, timezone
from forex_phase5 import load_live
from forex_phase5.discovery import run_scan, submit_leads, SearchLog, FREEZE_DATE, window_table
from forex_phase4 import Phase4Store
from forex_phase2 import ResearchStore
ap=argparse.ArgumentParser(); ap.add_argument("--data",required=True); ap.add_argument("--mode",choices=["forward","history"],required=True)
ap.add_argument("--from",dest="d0",default=None); ap.add_argument("--to",dest="d1",default=None); ap.add_argument("--log",default="forex_phase5_search_log.jsonl"); ap.add_argument("--p4",default="forex_phase4.db"); a=ap.parse_args()
d0=date.fromisoformat(a.d0) if a.d0 else FREEZE_DATE; d1=date.fromisoformat(a.d1) if a.d1 else datetime.now(timezone.utc).date()
bars={p:load_live(p,sorted(glob.glob(a.data.format(pair=p.lower()))),keep_days=None) for p in ("EURUSD","GBPUSD","USDJPY")}
log=SearchLog(os.path.join(ROOT,a.log)); S4=Phase4Store(os.path.join(ROOT,a.p4)); S2=ResearchStore(os.path.join(ROOT,"forex_phase2.db"))
import sqlite3, json
reg=[(h["hyp_id"],h["status"],h["statement"]) for h in (S2.get_hypothesis(r["hyp_id"]) for r in [dict(hyp_id=f"H-{i:03d}") for i in range(1,18)]) if h]
P,L=run_scan(bars,d0,d1,a.mode,log,datetime.now(timezone.utc)); ids=submit_leads(S4,L,a.mode,d0,d1,reg)
out=os.path.join(ROOT,"results",f"phase5_discovery_{a.mode}_{d0}_{d1}.csv"); P.to_csv(out,index=False)
print(f"probes {len(P)} | leads {len(L)} | strong {int(P.strong.sum()) if len(P) else 0} | queued {len(ids)} | cumulative search burden now {log.burden()} | log {log.verify() or 'ok'}")
if len(L): print(L[["win","pair","feature","value","n","up_rate","call","q","p_burden"]].head(15).round(4).to_string(index=False))
