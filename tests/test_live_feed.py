import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from forex_phase5.live_feed import parse_candles, append_csv, last_time, COLUMNS
from forex_phase5.feed import load_live
SAMPLE = {"instrument": "EUR_USD", "granularity": "M1", "candles": [
    {"complete": True, "volume": 12, "time": "2026-12-14T10:00:00.000000000Z", "bid": {"o": "1.07800", "h": "1.07810", "l": "1.07795", "c": "1.07805"}, "ask": {"o": "1.07808", "h": "1.07818", "l": "1.07803", "c": "1.07813"}},
    {"complete": True, "volume": 9, "time": "2026-12-14T10:01:00.000000000Z", "bid": {"o": "1.07805", "h": "1.07812", "l": "1.07800", "c": "1.07810"}, "ask": {"o": "1.07813", "h": "1.07820", "l": "1.07808", "c": "1.07818"}},
    {"complete": False, "volume": 1, "time": "2026-12-14T10:02:00.000000000Z", "bid": {"o": "1.0", "h": "1.0", "l": "1.0", "c": "1.0"}, "ask": {"o": "1.0", "h": "1.0", "l": "1.0", "c": "1.0"}}]}

def test_parse_keeps_only_complete_candles_in_research_format():
    rows = parse_candles(SAMPLE); assert len(rows) == 2 and rows[0] == ["2026-12-14 10:00", "1.07800", "1.07810", "1.07795", "1.07805", "1.07808", "1.07818", "1.07803", "1.07813"]

def test_append_is_idempotent_and_loadable(tmp_path):
    p = str(tmp_path / "eurusd_1m_live.csv"); rows = parse_candles(SAMPLE)
    assert append_csv(p, rows) == 2 and append_csv(p, rows) == 0 and str(last_time(p)).startswith("2026-12-14 10:01")
    assert open(p).readline().strip().split(",") == COLUMNS
    b = load_live("EURUSD", [p]); assert b.n == 2 and abs(b.a["bid_o"][0] - 1.078) < 1e-9

def test_load_live_tolerates_overlap_and_trims(tmp_path):
    t = pd.date_range("2026-01-01", periods=200 * 1440 // 10, freq="10min"); df = pd.DataFrame({"time": t.strftime("%Y-%m-%d %H:%M"), **{k: 1.1 for k in COLUMNS[1:]}})
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"; df.iloc[:1800].to_csv(a, index=False); df.iloc[1700:].to_csv(b, index=False)      # overlapping files
    bars = load_live("EURUSD", [str(a), str(b)], keep_days=130); assert bars.n <= 130 * 1440 + 10 and not np.isnan(bars.a["bid_o"]).all()
