import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from forex_phase5.integrity import compare, render

def _rows(n=600, seed=1, shift=0, noise=0.0, drop=0.0):
    rng = np.random.default_rng(seed); t = pd.date_range("2026-12-29 00:00", periods=n + 10, freq="min"); px = 1.10 + np.cumsum(rng.normal(0, 0.00005, n + 10))
    df = pd.DataFrame(dict(time=t, bid_o=px - 0.00003, bid_h=px, bid_l=px, bid_c=np.r_[px[1:], px[-1]] - 0.00003, ask_o=px + 0.00003, ask_h=px, ask_l=px, ask_c=np.r_[px[1:], px[-1]] + 0.00003))
    d = df.iloc[:n]; live = df.copy().iloc[:n].copy(); live["time"] = live["time"] + pd.Timedelta(minutes=shift)
    for c in ("bid_o", "bid_c", "ask_o", "ask_c"): live[c] = live[c] + rng.normal(0, noise, len(live))
    if drop: live = live.sample(frac=1 - drop, random_state=2).sort_values("time")
    return d.assign(time=d["time"].dt.strftime("%Y-%m-%d %H:%M")).values.tolist(), live.assign(time=live["time"].dt.strftime("%Y-%m-%d %H:%M"))

DS, DE = pd.Timestamp("2026-12-29"), pd.Timestamp("2026-12-30")

def test_matching_files_are_ok():
    rows, live = _rows(); r = compare("EURUSD", rows, live, DS, DE); assert r["status"] == "OK" and r["coverage"] == 1.0 and r["best_time_shift_min"] == 0

def test_missing_minutes_are_flagged():
    rows, live = _rows(drop=0.08); r = compare("EURUSD", rows, live, DS, DE); assert r["status"] == "FAIL" and r["coverage"] < 0.95 and r["missing_in_live"] > 0

def test_a_time_offset_is_detected():
    rows, live = _rows(shift=3); r = compare("EURUSD", rows, live, DS, DE); assert r["best_time_shift_min"] != 0 and r["status"] == "FAIL"

def test_price_gap_is_flagged_and_no_data_is_skipped():
    rows, live = _rows(noise=0.0006); r = compare("EURUSD", rows, live, DS, DE); assert r["p95_abs_diff_pips"] > 1.0 and r["status"] in ("WARN", "FAIL")
    assert compare("EURUSD", [], live, DS, DE)["status"] == "SKIPPED"
    assert "SKIPPED" in render("2026-12-29", [compare("EURUSD", [], live, DS, DE)])


def test_the_known_clock_offset_alone_is_not_an_alert():
    rows, live = _rows(shift=1)   # live labels one minute later than the reference = best shift -1
    r = compare("EURUSD", rows, live, DS, DE); assert r["best_time_shift_min"] == -1 and r["status"] == "OK" and r["known_clock_offset_min"] == -1

def test_a_new_offset_is_still_an_alert():
    rows, live = _rows(shift=3); r = compare("EURUSD", rows, live, DS, DE); assert r["status"] == "FAIL" and any("NEW or changed" in i for i in r["issues"])
