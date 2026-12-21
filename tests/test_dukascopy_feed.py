import sys, os, lzma, struct, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import date
from forex_phase5.dukascopy_feed import parse_day, day_url, REC
def make(order, n=300, seed=1, flat=0):
    rnd = random.Random(seed); px = 108000; out = b""
    for i in range(flat): out += REC.pack(i * 60, px, px, px, px, 0.0)
    for i in range(n):
        o = px; c = o + rnd.randint(-8, 8); h = max(o, c) + rnd.randint(0, 5); l = min(o, c) - rnd.randint(0, 5); px = c
        ohlc = {"o": o, "h": h, "l": l, "c": c}; out += REC.pack((i + flat) * 60, *[ohlc[k] for k in order], 1.0)
    return lzma.compress(out)
def test_url_uses_zero_based_month():
    assert day_url("EURUSD", date(2026, 12, 14), "BID").endswith("/EURUSD/2026/11/14/BID_candles_min_1.bi5")
def test_order_is_detected_for_common_layouts():
    for order in ("ohlc", "ocl" + "h", "ochl" if False else "ochl"):
        rows = parse_day("EURUSD", date(2026, 12, 14), make(order)); assert len(rows) == 300
        for t, o, h, l, c in rows: assert l <= min(o, c) + 1e-12 and h >= max(o, c) - 1e-12
        assert abs(rows[1][1] - rows[0][4]) < 3e-5
    assert str(rows[1][0]).startswith("2026-12-14 00:01")
def test_empty_file_is_no_rows():
    assert parse_day("USDJPY", date(2026, 12, 13), b"") == []
def test_download_retries_503_then_succeeds(monkeypatch):
    import urllib.error, urllib.request
    from forex_phase5 import dukascopy_feed as D
    calls = {"n": 0}
    class R:
        def __enter__(s): return s
        def __exit__(s, *a): pass
        def read(s): return b"ok"
    def fake(req, timeout=0):
        calls["n"] += 1
        if calls["n"] < 3: raise urllib.error.HTTPError("u", 503, "x", {}, None)
        return R()
    monkeypatch.setattr(urllib.request, "urlopen", fake)
    assert D.download("http://x", sleep=lambda s: None) == b"ok" and calls["n"] == 3

def test_flat_weekend_bars_first_do_not_break_detection():
    for order in ("ochl", "ohlc"):
        rows = parse_day("USDJPY", date(2026, 12, 14), make(order, n=400, flat=1000))
        for t, o, h, l, c in rows: assert l <= min(o, c) + 1e-12 and h >= max(o, c) - 1e-12
def test_status_windows_and_formatting():
    from datetime import datetime, timezone
    from forex_phase5.status import window_now, next_window, _fmt
    from datetime import timedelta
    t = datetime(2026, 12, 21, 8, 0, tzinfo=timezone.utc)       # 03:00 New York: London window
    n, end = window_now(t); assert n == "London" and end.hour == 5
    t2 = datetime(2026, 12, 21, 16, 0, tzinfo=timezone.utc)     # 11:00 NY mid-morning
    assert window_now(t2)[0].startswith("London close")
    t3 = datetime(2026, 12, 21, 18, 0, tzinfo=timezone.utc)     # 13:00 NY: between windows; next is Asian at 20:00
    assert window_now(t3)[0] is None and next_window(t3)[0] == "Asian"
    assert _fmt(timedelta(minutes=135)) == "2h 15m"
