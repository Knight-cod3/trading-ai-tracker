"""Free 1-minute bid/ask candles from Dukascopy's public datafeed (the same source as the research data; no account or token).
Files: https://datafeed.dukascopy.com/datafeed/{PAIR}/{YYYY}/{MM-1:02d}/{DD:02d}/{BID|ASK}_candles_min_1.bi5 (LZMA-compressed, month is ZERO-based).
Record layout: 24 bytes big-endian = 5 int32 (time offset in seconds from 00:00 UTC of the file's day + 4 prices as integers) + float32 volume.
The ORDER of the four price fields is not certain from documentation, so parse_day() detects it from the data (low <= open,close <= high, and open ~ previous close).
NOT tested against the real service from this environment (no network); the parser is tested on synthetic files in the assumed format."""
from __future__ import annotations
import itertools, lzma, time, struct, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
BASE = "https://datafeed.dukascopy.com/datafeed"
INSTRUMENTS = ("EURUSD", "GBPUSD", "USDJPY")
REC = struct.Struct(">5if")
def divisor(pair): return 1000.0 if pair.endswith("JPY") else 100000.0
def day_url(pair, day, side): return f"{BASE}/{pair}/{day.year}/{day.month-1:02d}/{day.day:02d}/{side}_candles_min_1.bi5"
def download(url, timeout=30, retries=4, sleep=time.sleep):
    """404/403 = no file (weekend, holiday, not published yet). 429/5xx and network errors are retried with growing waits (the server throttles bursts)."""
    for k in range(retries + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 403): return b""
            if k == retries or (e.code < 500 and e.code != 429): raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k == retries: raise
        sleep(3 * 2 ** k)
def decode(raw):
    if not raw: return []
    data = lzma.decompress(raw); n = len(data) // REC.size
    return [REC.unpack_from(data, i * REC.size) for i in range(n)]
PRIOR = (0, 3, 2, 1)   # (open, high, low, close) positions for the layout time,open,close,low,high that Dukascopy/JForex use; kept on ties
def detect_order(recs):
    """Return (idx_open, idx_high, idx_low, idx_close) into the four price ints that best fits OHLC logic. Only bars that moved are used (flat weekend filler bars fit every layout),
    the layout above wins ties, and open ~ previous close breaks the open/close ambiguity."""
    live = [r for r in recs if len(set(r[1:5])) > 1][:3000]
    if not live: return PRIOR
    cands = [PRIOR] + [q for q in itertools.permutations(range(4)) if q != PRIOR]; best, best_s = PRIOR, -1
    for perm in cands:
        io, ih, il, ic = perm; s = 0; prev = None
        for r in live:
            p = r[1:5]; o, h, l, c = p[io], p[ih], p[il], p[ic]
            s += 3 * (l <= min(o, c) and h >= max(o, c)); s += (prev is not None and abs(o - prev) <= 2); prev = c
        if s > best_s: best, best_s = perm, s
    return best
def parse_day(pair, day, raw, order=None):
    """-> list of (minute_utc: datetime, o, h, l, c) as floats."""
    recs = decode(raw)
    if not recs: return []
    order = order or detect_order(recs); io, ih, il, ic = order; d = divisor(pair); base = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    return [(base + timedelta(seconds=r[0]), r[1:5][io] / d, r[1:5][ih] / d, r[1:5][il] / d, r[1:5][ic] / d) for r in recs]
def fetch_day(pair, day):
    """Rows in the research CSV format: [time, bid_o,bid_h,bid_l,bid_c, ask_o,ask_h,ask_l,ask_c], only minutes present in BOTH files."""
    b = {t: v for t, *v in parse_day(pair, day, download(day_url(pair, day, "BID")))}
    a = {t: v for t, *v in parse_day(pair, day, download(day_url(pair, day, "ASK")))}
    fmt = "{:.5f}" if not pair.endswith("JPY") else "{:.3f}"
    return [[t.strftime("%Y-%m-%d %H:%M")] + [fmt.format(x) for x in b[t]] + [fmt.format(x) for x in a[t]] for t in sorted(b) if t in a]
