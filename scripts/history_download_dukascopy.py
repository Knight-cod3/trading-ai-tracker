"""Download one pair-year of Dukascopy 1-minute bid/ask candles to data/history/{pair}_{year}.csv.gz (research format, UTC). Resumable: days already in the file are skipped.
Failures (throttling, timeouts) are listed in {pair}_{year}.failed.txt and skipped, so one bad day never blocks the year; re-run to retry them. Saturdays have no data and are not requested."""
import sys, os, time, gzip, csv, argparse
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from datetime import date, datetime, timedelta, timezone
from forex_phase5.dukascopy_feed import fetch_day
from forex_phase5.live_feed import COLUMNS
def days_of_year(y, today=None):
    d = date(y, 1, 1); end = min(date(y, 12, 31), (today or datetime.now(timezone.utc).date()))
    while d <= end:
        if d.weekday() != 5: yield d
        d += timedelta(days=1)
def run(pair, year, out_dir, fetch=fetch_day, pace=0.25, budget_s=None):
    os.makedirs(out_dir, exist_ok=True); path = os.path.join(out_dir, f"{pair.lower()}_{year}.csv.gz"); failed_path = os.path.join(out_dir, f"{pair.lower()}_{year}.failed.txt")
    done = set()
    if os.path.exists(path):
        with gzip.open(path, "rt") as f:
            next(f, None)
            for line in f: done.add(line[:10])
    failed = []; added = 0; n_done = 0; t_end = time.time() + budget_s if budget_s else None; new = not os.path.exists(path)
    with gzip.open(path, "at", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(COLUMNS)
        for d in days_of_year(year):
            if d.isoformat() in done: continue
            if t_end and time.time() > t_end: failed.append(d.isoformat() + " (time budget)"); continue
            t0 = time.time()
            try:
                rows = fetch(pair, datetime(d.year, d.month, d.day)); w.writerows(rows); added += len(rows); f.flush()
            except Exception as e: failed.append(f"{d.isoformat()} {type(e).__name__}")
            n_done += 1
            if n_done % 10 == 0 or time.time() - t0 > 20: print(f"{d} done={n_done} failed={len(failed)} last_day_secs={time.time()-t0:.1f}", flush=True)
            time.sleep(pace)
    open(failed_path, "w").write("\n".join(failed) + ("\n" if failed else ""))
    return added, failed
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--pair", required=True); ap.add_argument("--year", type=int, required=True); ap.add_argument("--out", default=os.path.join(ROOT, "data", "history")); ap.add_argument("--budget-min", type=float, default=300); a = ap.parse_args()
    added, failed = run(a.pair, a.year, a.out, budget_s=a.budget_min * 60); print(f"{a.pair} {a.year}: +{added} minute rows, {len(failed)} day(s) failed/skipped" + (": " + ", ".join(failed[:8]) if failed else ""))
