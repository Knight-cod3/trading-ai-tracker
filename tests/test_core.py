import math, sqlite3
from datetime import datetime, timezone, timedelta
import pytest
from forex_phase1.core import *

UTC = timezone.utc
T0 = datetime(2026, 1, 5, 13, 0, tzinfo=UTC)
EUR = Instrument("EURUSD", "EUR", "USD", .0001, 5)
JPY = Instrument("USDJPY", "USD", "JPY", .01, 3)

def snap(**kw):
    d = dict(snapshot_id="s1", observed_at=T0, received_at=T0, instrument="EURUSD", session="LONDON_OPEN",
             bid=1.1, ask=1.1001, source="test")
    d.update(kw); return MarketSnapshot(**d)

def cm(**kw):
    d = dict(model_id="m1", instrument="EURUSD", spread_pips=1.0, effective_from=T0); d.update(kw)
    return CostModel(**d)

# ---- expectancy
def test_expectancy_and_ambiguous():
    r = calculate_expectancy(.4, .4, 1.5, 1, .1)
    assert r["expectancy_r"] == pytest.approx(.1) and r["ambiguous_probability"] == pytest.approx(.2)

def test_probability_guard():
    with pytest.raises(ValueError): calculate_expectancy(.7, .4, 1, 1)

def test_breakeven_flag_unreachable():
    r = calculate_expectancy(.5, .5, .2, 1, .5)   # earlier version returned 1.25 with no warning
    assert r["break_even_win_rate_among_decisive"] > 1 and r["break_even_reachable"] is False

def test_breakeven_matches_zero_expectancy():
    r = calculate_expectancy(.4, .4, 1.5, 1.0, .1)
    p = r["break_even_win_rate_among_decisive"]; d = .8
    assert d * (p * 1.5 - (1 - p) * 1.0) - .1 == pytest.approx(0, abs=1e-12)

def test_expectancy_rejects_nan():
    with pytest.raises(ValueError): calculate_expectancy(float("nan"), .4, 1, 1)

def test_summary_ci_and_flag():
    s = summarize_r_results([1.5, -1, 0, -1, 1.5])
    assert s["expectancy_r"] == pytest.approx(.2) and s["flat_rate"] == pytest.approx(.2) and s["n_at_least_30"] is False
    big = summarize_r_results([1] * 40 + [-1] * 60)
    assert big["n_at_least_30"] and big["expectancy_ci95_naive"][1] < 0   # clearly negative
    with pytest.raises(ValueError): summarize_r_results([])
    with pytest.raises(ValueError): summarize_r_results([1, float("inf")])

# ---- instruments
def test_pip_values():
    assert pip_value_per_lot(EUR, "USD") == pytest.approx(10)
    assert pip_value_per_lot(JPY, "USD", {"USDJPY": 150}) == pytest.approx(1000 / 150)

def test_missing_conversion_path():
    with pytest.raises(ValueError): pip_value_per_lot(JPY, "USD")

def test_wrong_pip_rejected():
    with pytest.raises(ValueError): Instrument("USDJPY", "USD", "JPY", .0001, 3)
    with pytest.raises(ValueError): Instrument("EURUSD", "EUR", "USD", .01, 5)
    with pytest.raises(ValueError): Instrument("EURUSD", "EUR", "USD", .0001, 2)
    Instrument("EURUSD", "EUR", "USD", .0001, 5)
    Instrument("EURUSD", "EUR", "USD", .0001, 4)  # 4-digit quotes are legal

def test_symbol_mismatch():
    with pytest.raises(ValueError): Instrument("EURGBP", "EUR", "USD", .0001, 5)

# ---- costs
def test_cost_model_total_matches_hand_calc():
    c = calculate_trade_cost(EUR, cm(spread_pips=1, commission_round_turn_per_lot=7, slippage_pips_per_side=.2))
    assert c["total_cost"] == pytest.approx(10 + 4 + 7)

def test_commission_included_in_pips():   # regression: earlier version reported 1.4 pips here
    c = calculate_trade_cost(EUR, cm(spread_pips=1, commission_round_turn_per_lot=7, slippage_pips_per_side=.2))
    assert c["estimated_cost_pips"] == pytest.approx(1 + .4 + .7)

def test_cost_in_r_scales_with_stop():
    m = cm(spread_pips=1.2, commission_round_turn_per_lot=7, slippage_pips_per_side=.2)
    assert cost_in_r(EUR, m, 5)["cost_r"] == pytest.approx(2.3 / 5)
    assert cost_in_r(EUR, m, 50)["cost_r"] == pytest.approx(2.3 / 50)

def test_spread_override_avoids_double_count():
    m = cm(spread_pips=3.0, slippage_pips_per_side=.1)
    assert cost_in_r(EUR, m, 10, spread_pips_override=0.0)["cost_r"] == pytest.approx(.2 / 10)

def test_swap_sign_and_weighting():
    m = cm(spread_pips=0, swap_long_pips_per_lot_per_night=-.5, swap_short_pips_per_lot_per_night=.2)
    # broker convention: long swap -0.5 = you PAY 0.5/night -> cost +1.5 pips; short +0.2 = you RECEIVE -> cost -0.6
    assert calculate_trade_cost(EUR, m, nights_held=3)["swap_pips"] == pytest.approx(1.5)
    assert calculate_trade_cost(EUR, m, nights_held=3, direction="short")["swap_pips"] == pytest.approx(-.6)

def test_cost_model_requires_explicit_time_and_finite():
    with pytest.raises(ValueError): CostModel("m", "EURUSD", 1.0)
    with pytest.raises(ValueError): cm(spread_pips=float("nan"))
    with pytest.raises(ValueError): cm(swap_long_pips_per_lot_per_night=float("inf"))
    with pytest.raises(ValueError): cm(spread_pips=-1)
    with pytest.raises(ValueError): cost_in_r(EUR, cm(), 0)

def test_cost_model_instrument_mismatch():
    with pytest.raises(ValueError): calculate_trade_cost(JPY, cm())

# ---- snapshots
def test_nan_inf_prices_rejected():          # regression: NaN used to pass validation
    for b, a in ((float("nan"), 1.1), (1.1, float("nan")), (1.1, float("inf")), (float("-inf"), 1.1)):
        with pytest.raises(ValueError): snap(bid=b, ask=a)

def test_bid_ask_ordering_and_positive():
    with pytest.raises(ValueError): snap(bid=1.2, ask=1.1)
    with pytest.raises(ValueError): snap(bid=0, ask=1)

def test_naive_and_non_utc_timestamps_rejected():
    with pytest.raises(ValueError): snap(observed_at=datetime(2026, 1, 1), received_at=datetime(2026, 1, 1))
    est = timezone(timedelta(hours=-5))
    with pytest.raises(ValueError): snap(observed_at=T0.astimezone(est))

def test_receipt_before_observation_rejected():
    with pytest.raises(ValueError): snap(received_at=T0 - timedelta(seconds=1))

def test_session_label_validated():
    with pytest.raises(ValueError): snap(session="lOnDoN-ish typo")
    snap(session="UNLABELLED")

def test_features_need_formula_when_derived():
    snap(features={"mid": {"value": 1.1, "kind": "derived", "formula": "(bid+ask)/2"}})
    with pytest.raises(ValueError): snap(features={"x": {"value": 1, "kind": "derived"}})
    with pytest.raises(ValueError): snap(features={"x": 1.0})
    with pytest.raises(ValueError): snap(features={"x": {"value": float("nan"), "kind": "raw"}})

def test_percentile_and_atr_bounds():
    with pytest.raises(ValueError): snap(volatility_percentile=1.2)
    with pytest.raises(ValueError): snap(atr_pips=-1)
    with pytest.raises(ValueError): snap(session_high=1.0, session_low=1.2)


# ---- regression tests for independent-review findings
def test_ci_arithmetic_exact():                      # pins 1.96 and the n-1 divisor (mutations survived before)
    s = summarize_r_results([1.0, -1.0, 1.0, -1.0])  # mean 0, sample sd = sqrt(4/3)
    assert s["stdev_r"] == pytest.approx(math.sqrt(4 / 3))
    assert s["stderr_r"] == pytest.approx(math.sqrt(4 / 3) / 2)
    assert s["expectancy_ci95_naive"][1] == pytest.approx(1.96 * math.sqrt(4 / 3) / 2)

def test_profit_factor_undefined_without_losses_is_none():
    assert summarize_r_results([1, 2])["profit_factor"] is None

def test_swap_credit_gives_negative_cost_r_and_expectancy_accepts_it():
    m = cm(spread_pips=0, swap_long_pips_per_lot_per_night=3.0)      # +3 = broker pays you 3 pips/night
    c = cost_in_r(EUR, m, 10, nights_held=1)["cost_r"]
    assert c == pytest.approx(-0.3)
    assert cost_in_r(EUR, cm(spread_pips=0, swap_long_pips_per_lot_per_night=-3.0), 10, nights_held=1)["cost_r"] == pytest.approx(0.3)
    assert calculate_expectancy(.5, .5, 1, 1, c)["expectancy_r"] == pytest.approx(0.3)

def test_commission_converted_when_account_currency_overridden():
    m = cm(spread_pips=0, commission_round_turn_per_lot=7, account_currency="USD")
    c = calculate_trade_cost(EUR, m, account_currency="EUR", conversion_rates={"EURUSD": 1.10})
    assert c["commission_cost"] == pytest.approx(7 / 1.10)
    assert c["commission_pips"] == pytest.approx((7 / 1.10) / (10 / 1.10))   # = 0.7 pips in any currency

def test_numpy_scalars_accepted():
    np = pytest.importorskip("numpy")
    snap(bid=np.float64(1.1), ask=np.float32(1.1002))
    calculate_expectancy(np.float64(.4), np.float64(.4), 1.5, 1.0)

def test_int_and_float_prices_equivalent():
    assert snap(bid=1, ask=2).to_dict() == snap(bid=1.0, ask=2.0).to_dict()
