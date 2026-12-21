"""Shared helpers for the live 1-minute CSV files (research format, UTC). Prices come from Dukascopy (dukascopy_feed.py). parse_candles is kept for the tests and any other provider that returns candles in the same JSON shape."""
from __future__ import annotations
import csv, os
from datetime import datetime, timedelta, timezone
INSTRUMENTS = ("EURUSD", "GBPUSD", "USDJPY")
COLUMNS = ["time", "bid_o", "bid_h", "bid_l", "bid_c", "ask_o", "ask_h", "ask_l", "ask_c"]

def parse_candles(payload: dict):
    """Candle JSON shape: {'candles': [{'time': '2016-10-17T15:00:00.000000000Z', 'complete': true, 'bid': {'o','h','l','c'}, 'ask': {...}}]}. Only COMPLETE candles are kept."""
    rows = []
    for c in payload.get("candles", []):
        if not c.get("complete"): continue
        t = datetime.fromisoformat(c["time"][:19] + "+00:00").replace(second=0)
        rows.append([t.strftime("%Y-%m-%d %H:%M")] + [c["bid"][k] for k in "ohlc"] + [c["ask"][k] for k in "ohlc"])
    return rows

def last_time(path):
    if not os.path.exists(path): return None
    with open(path, "rb") as f:
        f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 4096)); lines = f.read().decode().strip().splitlines()
    try: return datetime.fromisoformat(lines[-1].split(",")[0].replace(" ", "T") + ":00+00:00")
    except Exception: return None

def append_csv(path, rows):
    """Append rows newer than the file's last timestamp (idempotent)."""
    new = not os.path.exists(path); lt = last_time(path)
    rows = [r for r in rows if lt is None or datetime.fromisoformat(r[0].replace(" ", "T") + ":00+00:00") > lt]
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(COLUMNS)
        w.writerows(rows)
    return len(rows)
