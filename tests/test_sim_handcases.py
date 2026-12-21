import numpy as np, pytest
from forex_study.sim import *

PIP4 = 1e-4
def arrays(n=20, bid=1.1000, spread=1.0):
    a = {}
    for k in "ohlc":
        a["bid_" + k] = np.full(n, bid); a["ask_" + k] = np.full(n, round(bid + spread * PIP4, 5))
    return a
def run(a, direction="long", T=5, S=5, H=10, idx=(0,), markup=0.0, **kw):
    return simulate_cell(a, np.array(idx), direction, T, S, H, PIP4, markup, **kw)
# entry for longs = ask_o[0] = 1.1001 ; for shorts = bid_o[0] = 1.1000

def test_long_target_exact_touch_with_float_hazard():
    a = arrays(); a["ask_o"][0] = 1.10005; a["bid_h"][1] = 1.10055      # 5.0 pips exactly; 1.10005+0.0005 != 1.10055 in binary
    r = run(a); assert r.outcome[0] == TARGET and r.net_r["primary"][0] == pytest.approx((5 - .2) / 5)

def test_long_target_requires_touch_not_near_miss():
    a = arrays(); a["bid_h"][3] = 1.10059                                 # 4.9 pips
    assert run(a).outcome[0] == TIMEOUT

def test_long_stop_and_net():
    a = arrays(); a["bid_l"][2] = 1.0996                                  # entry 1.1001 -> -5 pips
    r = run(a); assert r.outcome[0] == STOP and r.net_r["primary"][0] == pytest.approx((-5 - .2 - .2) / 5)

def test_gap_through_stop_fills_at_open():
    a = arrays(); a["bid_o"][2] = 1.0990; a["bid_l"][2] = 1.0985          # opens 11 pips below entry
    r = run(a); assert r.net_r["primary"][0] == pytest.approx((-11 - .4) / 5)

def test_ambiguous_bar_three_modes():
    a = arrays(); a["bid_h"][4] = 1.1006; a["bid_l"][4] = 1.0996
    r = run(a); assert r.outcome[0] == AMBIGUOUS
    assert r.net_r["primary"][0] == pytest.approx(-1.08) and r.net_r["ambig_win"][0] == pytest.approx(0.96)
    assert r.net_r["ambig_split"][0] == pytest.approx((-1.08 + 0.96) / 2)

def test_target_in_earlier_bar_than_stop_is_a_win_and_vice_versa():
    a = arrays(); a["bid_h"][2] = 1.1006; a["bid_l"][5] = 1.0990
    assert run(a).outcome[0] == TARGET
    b = arrays(); b["bid_l"][2] = 1.0990; b["bid_h"][5] = 1.1010
    assert run(b).outcome[0] == STOP

def test_timeout_uses_close_of_last_bar_before_entry_plus_H():
    a = arrays(); a["bid_c"][9] = 1.1003; a["bid_c"][10] = 1.1050         # bar 10 is outside H=10
    r = run(a); assert r.outcome[0] == TIMEOUT and r.net_r["primary"][0] == pytest.approx((2 - .4) / 5)

def test_short_mirror():
    a = arrays(); a["ask_l"][3] = 1.0995                                   # entry bid 1.1000 -> -5 pips
    r = run(a, "short"); assert r.outcome[0] == TARGET and r.net_r["primary"][0] == pytest.approx(.96)
    b = arrays(); b["ask_h"][2] = 1.1005
    r = run(b, "short"); assert r.outcome[0] == STOP and r.net_r["primary"][0] == pytest.approx(-1.08)

def test_markup_widens_quotes_not_a_post_hoc_deduction():
    a = arrays(); r0 = run(a); r1 = run(a, markup=1.0)
    assert r0.net_r["primary"][0] - r1.net_r["primary"][0] == pytest.approx(1.0 / 5)     # 1 pip round trip
    # and the widened stop triggers EARLIER: a 4.6-pip adverse bid move hits a 5-pip stop under +1.0 pip markup
    b = arrays(); b["bid_l"][2] = 1.10010 - 0.00046
    assert run(b).outcome[0] == TIMEOUT and run(b, markup=1.0).outcome[0] == STOP

def test_missing_minutes_are_skipped_not_discarded():
    a = arrays(); a["bid_h"][2:7] = np.nan; a["ask_h"][2:7] = np.nan
    for k in PRICE_KEYS: a[k][4:7] = np.nan
    a["bid_h"][8] = 1.1006
    assert run(a).outcome[0] == TARGET                                     # still evaluated across the hole

def test_missing_entry_bar_and_end_of_data():
    a = arrays(); 
    for k in PRICE_KEYS: a[k][0] = np.nan
    r = run(a, idx=(0, -1, 15)); assert list(r.outcome) == [DISCARD] * 3
    assert list(r.discard_reason) == ["no_entry_bar", "no_entry_bar", "range"]
    assert np.isnan(r.net_r["primary"]).all()

def test_entry_wait_rule():
    a = arrays()
    for k in PRICE_KEYS: a[k][0:3] = np.nan
    assert list(resolve_entry_idx(a, np.array([0, 9]))) == [3, 9]
    assert list(resolve_entry_idx(a, np.array([0]), max_wait=2)) == [-1]

def test_conservative_target_fill_needs_trade_through():
    a = arrays(); a["bid_h"][3] = 1.1006                                   # exactly 5.0 pips
    assert run(a).outcome[0] == TARGET and run(a, target_extra_pips=0.1).outcome[0] == TIMEOUT

def test_jpy_pip():
    a = {}
    for k in "ohlc": a["bid_" + k] = np.full(20, 150.000); a["ask_" + k] = np.full(20, 150.010)
    a["bid_h"][2] = 150.060                                                # entry 150.010 -> +5.0 pips (pip=0.01)
    r = simulate_cell(a, np.array([0]), "long", 5, 5, 10, 0.01, 0.0)
    assert r.outcome[0] == TARGET

def test_invalid_parameters():
    a = arrays()
    for bad in (dict(T=0), dict(S=-1), dict(H=0)):
        with pytest.raises(ValueError): run(a, **bad)
    with pytest.raises(ValueError): run(a, direction="sideways")


def test_stage_gating_blocks_holdout_and_trims_validation(tmp_path):
    import pandas as pd
    from forex_study.bars import load_pair
    stamps = ["2023-12-31 12:00", "2024-01-01 04:59", "2024-01-01 05:00", "2025-06-30 12:00", "2025-07-01 12:00"]
    f = tmp_path / "x.csv"
    pd.DataFrame([dict(time=t, **{k: 1.1 for k in PRICE_KEYS}) for t in stamps]).to_csv(f, index=False)
    mins = lambda a, b: int((pd.Timestamp(b) - pd.Timestamp(a)).total_seconds() // 60) + 1
    # 04:59 UTC on 1 Jan is 23:59 New York on 31 Dec -> development; 05:00 UTC is 00:00 NY on 1 Jan -> validation
    assert load_pair("EURUSD", [f]).n == mins(stamps[0], stamps[1])
    assert load_pair("EURUSD", [f], stage="validation").n == mins(stamps[0], stamps[3])
    with pytest.raises(PermissionError): load_pair("EURUSD", [f], stage="holdout")
    assert load_pair("EURUSD", [f], stage="holdout", unlock_holdout=True).n == mins(stamps[0], stamps[4])
    with pytest.raises(ValueError): load_pair("EURUSD", [f], stage="final")
