"""Nightly audit: re-score tracker calls of one finished UTC day on Dukascopy prices and append to a SEPARATE audit scorebook. Never touches the live record.
Usage: python scripts/audit_rescore.py --db state/forex_phase5_live.db --scores state/forex_phase5_scores.jsonl --audit audit --day YYYY-MM-DD [--rounds 4 --wait-min 5]
Day X needs Dukascopy days X and X+1 (so 8-hour calls finish), therefore the default day is two days before today (UTC). Days already in audit/done_days.json are skipped.
Exit code is always 0 unless the code itself is broken; Dukascopy being unreachable just leaves the day for the next run."""
import sys, os, json, time, argparse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from datetime import datetime, timedelta, timezone
from forex_phase5.dukascopy_feed import fetch_day, INSTRUMENTS
from forex_phase5.audit import load_predictions, build_bars, audit_day, summarize, render
ap = argparse.ArgumentParser(); ap.add_argument("--db", required=True); ap.add_argument("--scores", required=True); ap.add_argument("--audit", default="audit"); ap.add_argument("--day"); ap.add_argument("--max-days", type=int, default=3)
ap.add_argument("--rounds", type=int, default=4); ap.add_argument("--wait-min", type=float, default=5.0); a = ap.parse_args()
os.makedirs(a.audit, exist_ok=True); dp = os.path.join(a.audit, "done_days.json"); sp = os.path.join(a.audit, "audit_scorebook.jsonl")
done = set(json.load(open(dp))) if os.path.exists(dp) else set()
live = {}
for x in open(a.scores).read().splitlines():
    if x.strip(): r = json.loads(x); live[r["prediction_id"]] = r
last_ok = (datetime.now(timezone.utc) - timedelta(days=2)).date()
if a.day: todo = [datetime.strptime(a.day, "%Y-%m-%d").date()]
else:
    import sqlite3
    first = min(json.loads(c)["timestamp_utc"][:10] for (c,) in sqlite3.connect(a.db).execute("SELECT content_json FROM predictions"))
    d = datetime.strptime(first, "%Y-%m-%d").date(); todo = []
    while d <= last_ok:
        if str(d) not in done: todo.append(d)
        d += timedelta(days=1)
    todo = todo[-a.max_days:]   # newest few; older gaps are filled on later runs
print("days to audit:", [str(d) for d in todo], flush=True)
def fetch_pair_days(p, day):
    out = []
    for dd in (day, day + timedelta(days=1)):
        out += fetch_day(p, datetime(dd.year, dd.month, dd.day))
    return out
for day in sorted(todo):
    preds = load_predictions(a.db, day)
    if not preds:
        done.add(str(day)); print(day, "no calls", flush=True); continue
    need = sorted({p["instrument"] for p in preds}); got = {}; errs = {}
    for k in range(a.rounds):
        for p in need:
            if p in got: continue
            try: got[p] = fetch_pair_days(p, day)
            except Exception as e: errs[p] = str(e)[:100]; print(f"{day} {p}: attempt {k + 1}/{a.rounds} failed ({errs[p]})", flush=True)
        if len(got) == len(need): break
        if k < a.rounds - 1: time.sleep(a.wait_min * 60)
    if len(got) < len(need): print(day, "Dukascopy incomplete, left for the next run:", errs, flush=True); continue
    start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc); bars = {p: build_bars(p, got[p], start) for p in need}
    rows = audit_day(preds, bars, live, start + timedelta(days=2))
    have = set(json.loads(x)["prediction_id"] for x in open(sp).read().splitlines() if x.strip()) if os.path.exists(sp) else set()
    with open(sp, "a") as f:
        for r in rows:
            if r["prediction_id"] not in have: f.write(json.dumps(r, sort_keys=True) + "\n")
    done.add(str(day)); print(day, f"audited {len(rows)} calls", flush=True)
    json.dump(sorted(done), open(dp, "w"))
json.dump(sorted(done), open(dp, "w"))
allrows = [json.loads(x) for x in open(sp).read().splitlines() if x.strip()] if os.path.exists(sp) else []
if allrows:
    s = summarize(allrows); json.dump(s, open(os.path.join(a.audit, "summary.json"), "w"), indent=1); md = render(s); open(os.path.join(a.audit, "summary.md"), "w").write(md); print(md)
    if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(md)
