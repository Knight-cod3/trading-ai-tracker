import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime, timezone, timedelta
import pytest
from forex_phase5.twelvedata_feed import parse_values, fetch_range, active_now, credits_left, add_credits, TwelveDataError
def payload(n, start="2026-12-22 14:00:00"):
    t = datetime.strptime(start, "%Y-%m-%d %H:%M:%S")
    return {"meta": {"symbol": "EUR/USD"}, "status": "ok", "values": [dict(datetime=(t + timedelta(minutes=i)).strftime("%Y-%m-%d %H:%M:%S"), open="1.07000", high="1.07010", low="1.06990", close="1.07005") for i in range(n)]}
def test_parse_builds_bid_ask_and_drops_forming_minutes():
    now = datetime(2026, 12, 22, 14, 10, 30, tzinfo=timezone.utc); rows = parse_values("EURUSD", payload(12), now_utc=now)
    assert rows[-1][0] == "2026-12-22 14:08" and len(rows) == 9            # 14:09 and later are dropped
    assert rows[0][1:] == ["1.06995", "1.07005", "1.06985", "1.07000", "1.07005", "1.07015", "1.06995", "1.07010"]
def test_error_payload_raises():
    with pytest.raises(TwelveDataError): parse_values("EURUSD", {"code": 401, "message": "bad key", "status": "error"})
def test_fetch_chunks_long_ranges_and_paces():
    calls = []; sleeps = []
    def getter(url): calls.append(url); return {"status": "ok", "values": []}
    start = datetime(2026, 12, 1, tzinfo=timezone.utc); end = start + timedelta(minutes=10000)
    rows, used = fetch_range("EURUSD", "k", start, end, getter=getter, sleep=sleeps.append)
    assert used == 3 and len(calls) == 3 and len(sleeps) == 2 and "apikey=k" in calls[0]
def test_active_gate():
    f = lambda y, m, d, h, mi=0: active_now(datetime(y, m, d, h, mi, tzinfo=timezone.utc))
    assert f(2026, 12, 22, 8) is True            # 03:00 NY, London window
    assert f(2026, 12, 22, 18) is False          # 13:00 NY quiet spell
    assert f(2026, 12, 22, 21) is True           # 16:00 NY
    assert f(2026, 12, 22, 22) is False          # 17:00 NY: quiet until 19:30
    assert f(2026, 12, 19, 12) is False          # Saturday closed
def test_credit_counter(tmp_path):
    p = str(tmp_path / "c.json"); now = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
    assert credits_left(p, now) == 760; add_credits(p, now, 3); add_credits(p, now, 3); assert credits_left(p, now) == 754
    assert credits_left(p, now + timedelta(days=1)) == 760


def test_pacing_rule_skips_only_the_late_part_of_a_quarter_hour():
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "phase5_fetch_twelvedata.py")).read()
    assert "now.minute % 15 not in (10, 11, 12, 13, 14)" in src and "<=12*60" in src
