"""Nightly integrity check: compare yesterday's live prices with Dukascopy. Read-only. Writes integrity/report_YYYY-MM-DD.{json,md}; alerts only on a real problem.
Usage: python scripts/integrity_check_dukascopy.py [--day YYYY-MM-DD] [--live "data/live/{pair}_1m_live.csv"] [--out integrity]
Never fails the scheduler. Dukascopy being unreachable is reported as SKIPPED and is not an alert."""
import sys, os, json, time, argparse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import pandas as pd
from datetime import datetime, timedelta, timezone
from forex_phase5.dukascopy_feed import fetch_day, INSTRUMENTS
from forex_phase5.integrity import compare, render
from forex_phase5.delivery import Pusher
ap = argparse.ArgumentParser(); ap.add_argument("--day"); ap.add_argument("--live", default="data/live/{pair}_1m_live.csv"); ap.add_argument("--out", default="integrity"); ap.add_argument("--rounds", type=int, default=4); ap.add_argument("--wait-min", type=float, default=5.0); a = ap.parse_args()
day = datetime.strptime(a.day, "%Y-%m-%d").date() if a.day else (datetime.now(timezone.utc) - timedelta(days=1)).date()
ds = pd.Timestamp(day); de = ds + pd.Timedelta(days=1); os.makedirs(a.out, exist_ok=True)
def get_rows(p):
    try: return fetch_day(p, datetime(day.year, day.month, day.day)), ""
    except Exception as e: return None, str(e)[:120]
def work(p, rows):
    try: live = pd.read_csv(a.live.format(pair=p.lower()))
    except Exception as e: return dict(pair=p, status="FAIL", issues=[f"live file unreadable: {e}"], note="")
    return compare(p, rows, live, ds, de)
# Dukascopy's public feed throws 503s at cloud addresses in bursts: try every pair, then wait once and retry only the ones that failed.
got = {}; errs = {}
for k in range(a.rounds):
    for p in INSTRUMENTS:
        if p in got: continue
        rows, e = get_rows(p)
        if rows is not None: got[p] = rows
        else: errs[p] = e; print(f"{p}: attempt {k + 1}/{a.rounds} failed ({e})", flush=True)
    if len(got) == len(INSTRUMENTS): break
    if k < a.rounds - 1: time.sleep(a.wait_min * 60)
results = [work(p, got[p]) if p in got else dict(pair=p, status="SKIPPED", unavailable=True, note=f"Dukascopy unavailable after {a.rounds} tries: {errs.get(p, '')}") for p in INSTRUMENTS]
md = render(str(day), results); print(json.dumps([{k: v for k, v in r.items() if k in ('pair', 'mean_abs_diff_by_shift', 'mean_abs_diff_close_by_shift', 'return_correlation_by_shift')} for r in results])); jp = os.path.join(a.out, f"report_{day}.json")
json.dump(dict(day=str(day), results=results), open(jp, "w"), indent=1); open(os.path.join(a.out, f"report_{day}.md"), "w").write(md); print(md)
open(os.path.join(a.out, "COMPLETE" if not any(r.get("unavailable") for r in results) else "INCOMPLETE"), "w").write(str(day))
if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(md)
bad = [r for r in results if r["status"] in ("WARN", "FAIL")]
if bad:
    push = Pusher(os.path.join(a.out, "alert_state.json")); body = "\n".join(f"{r['pair']} {r['status']}: " + "; ".join(r.get("issues", [])) for r in bad)
    push.push("integrity", f"Price cross-check {day}: {len(bad)} pair(s) need a look", body + "\n\nThe live file was compared with Dukascopy. Nothing was changed.", key=f"xcheck:{day}")
