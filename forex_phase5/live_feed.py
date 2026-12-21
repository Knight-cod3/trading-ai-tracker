"""Live price feed from the OANDA v20 REST API (1-minute bid/ask candles, price=BA). A free OANDA practice (demo) account gives an API token.
The token is read from the environment (OANDA_TOKEN) and is never written to any file. NOT tested against the live service from this environment (no network); the parser is tested on a sample of the documented response format."""
from __future__ import annotations
import csv, json, os, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
HOSTS = {"practice": "https://api-fxpractice.oanda.com", "live": "https://api-fxtrade.oanda.com"}
INSTRUMENTS = {"EURUSD": "EUR_USD", "GBPUSD": "GBP_USD", "USDJPY": "USD_JPY"}
COLUMNS = ["time", "bid_o", "bid_h", "bid_l", "bid_c", "ask_o", "ask_h", "ask_l", "ask_c"]

def parse_candles(payload: dict):
    """Documented response: {'candles': [{'time': '2016-10-17T15:00:00.000000000Z', 'complete': true, 'bid': {'o','h','l','c'}, 'ask': {...}}]}. Only COMPLETE candles are kept."""
    rows = []
    for c in payload.get("candles", []):
        if not c.get("complete"): continue
        t = datetime.fromisoformat(c["time"][:19] + "+00:00").replace(second=0)
        rows.append([t.strftime("%Y-%m-%d %H:%M")] + [c["bid"][k] for k in "ohlc"] + [c["ask"][k] for k in "ohlc"])
    return rows

def fetch_range(pair, token, start: datetime, end: datetime, env="practice", timeout=30):
    """Fetch complete M1 bid/ask candles in [start, end), 5,000 per request."""
    out = []; cur = start; host = HOSTS[env]
    while cur < end:
        url = f"{host}/v3/instruments/{INSTRUMENTS[pair]}/candles?price=BA&granularity=M1&count=5000&from={cur.strftime('%Y-%m-%dT%H:%M:%S.000000000Z')}"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept-Datetime-Format": "RFC3339"})
        with urllib.request.urlopen(req, timeout=timeout) as r: payload = json.loads(r.read())
        rows = parse_candles(payload)
        if not payload.get("candles"): break
        out += rows; last = datetime.fromisoformat(payload["candles"][-1]["time"][:19] + "+00:00")
        if last + timedelta(minutes=1) <= cur: break
        cur = last + timedelta(minutes=1)
        if len(payload["candles"]) < 5000: break
    return [r for r in out if datetime.fromisoformat(r[0].replace(" ", "T") + ":00+00:00") < end]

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
