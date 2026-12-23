"""Near-real-time 1-minute candles from Twelve Data (free key: https://twelvedata.com). The key comes from the environment variable TWELVE_DATA_KEY and is never written to any file.
Twelve Data gives MID prices only (no bid/ask), so bid and ask are built as mid -/+ an ASSUMED half-spread (HALF_SPREAD_PIPS). Net-pip results are therefore approximate; direction hit rates are not affected.
Free plan: 8 requests/minute and ~800 credits/day (one credit per symbol per request); this module paces itself and keeps a daily credit counter.
NOT tested against the live service from this environment (no network); the parser is tested on the documented response shape."""
from __future__ import annotations
import json, os, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
BASE = "https://api.twelvedata.com/time_series"
SYMBOLS = {"EURUSD": "EUR/USD", "GBPUSD": "GBP/USD", "USDJPY": "USD/JPY"}
PIP = {"EURUSD": 1e-4, "GBPUSD": 1e-4, "USDJPY": 1e-2}
HALF_SPREAD_PIPS = {"EURUSD": 0.5, "GBPUSD": 0.6, "USDJPY": 0.6}      # ASSUMPTION: about a 1.0-1.2 pip all-in spread
NY = ZoneInfo("America/New_York")
DAILY_CAP = 760
class TwelveDataError(RuntimeError): pass

def parse_values(pair, payload, now_utc=None, margin_min=1):
    """-> rows in research CSV format. Drops the newest `margin_min` minutes (still forming) and anything not strictly complete."""
    if payload.get("status") == "error" or "values" not in payload: raise TwelveDataError(f"{payload.get('code')}: {payload.get('message', payload)}")
    now_utc = now_utc or datetime.now(timezone.utc); cutoff = now_utc.replace(second=0, microsecond=0) - timedelta(minutes=margin_min)
    h = HALF_SPREAD_PIPS[pair] * PIP[pair]; fmt = "{:.3f}" if pair.endswith("JPY") else "{:.5f}"; rows = []
    for v in payload["values"]:
        t = datetime.strptime(v["datetime"][:16], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
        if t >= cutoff: continue
        o, hi, lo, c = (float(v[k]) for k in ("open", "high", "low", "close"))
        rows.append([t.strftime("%Y-%m-%d %H:%M")] + [fmt.format(x - h) for x in (o, hi, lo, c)] + [fmt.format(x + h) for x in (o, hi, lo, c)])
    rows.sort(key=lambda r: r[0]); return rows

def _get(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout) as r: return json.loads(r.read())

def fetch_range(pair, key, start: datetime, end: datetime, getter=_get, sleep=time.sleep, pace_s=8.0, chunk_min=4800):
    """Fetch minutes in [start, end) in chunks of at most chunk_min minutes (the API returns at most 5,000 rows per request). Returns (rows, requests_used)."""
    out, used, cur = [], 0, start
    while cur < end:
        nxt = min(cur + timedelta(minutes=chunk_min), end)
        q = urllib.parse.urlencode(dict(symbol=SYMBOLS[pair], interval="1min", start_date=cur.strftime("%Y-%m-%d %H:%M:%S"), end_date=nxt.strftime("%Y-%m-%d %H:%M:%S"),
                                        outputsize=5000, timezone="UTC", order="ASC", format="JSON", apikey=key))
        for attempt in (0, 1):
            try: payload = getter(f"{BASE}?{q}"); used += 1; break
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt == 0: sleep(65); continue
                raise
        if payload.get("code") == 429 and not payload.get("values"):
            sleep(65); payload = getter(f"{BASE}?{q}"); used += 1
        if payload.get("code") == 400 and "No data" in str(payload.get("message", "")): payload = {"values": []}   # empty range (weekend)
        rows = parse_values(pair, payload) if payload.get("values") is not None and payload["values"] != [] else []
        out += rows; cur = nxt
        if cur < end: sleep(pace_s)
    return [r for r in out if datetime.strptime(r[0], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc) < end], used

# ---- schedule gate and credit counter ----
def active_now(now_utc):
    """True when the tracker should run: market open and not in the two quiet spells (NY 12:30-14:30 and 16:45-19:30) that no tracked rule uses. Saves credits (free plan ~800/day)."""
    ny = now_utc.astimezone(NY); wd, m = ny.weekday(), ny.hour * 60 + ny.minute
    open_ = wd <= 3 or (wd == 4 and m < 17 * 60) or (wd == 6 and m >= 17 * 60)
    if not open_: return False
    return not (12 * 60 + 30 <= m < 14 * 60 + 30 or 16 * 60 + 45 <= m < 19 * 60 + 30)
def credits_left(path, now_utc):
    day = now_utc.strftime("%Y-%m-%d")
    try: d = json.load(open(path)); used = d["used"] if d["day"] == day else 0
    except Exception: used = 0
    return DAILY_CAP - used
def add_credits(path, now_utc, n):
    day = now_utc.strftime("%Y-%m-%d")
    try: d = json.load(open(path))
    except Exception: d = {}
    used = (d.get("used", 0) if d.get("day") == day else 0) + n; json.dump({"day": day, "used": used}, open(path, "w"))
