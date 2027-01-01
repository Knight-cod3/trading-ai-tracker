import sys, os, json, numpy as np, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime, timedelta, timezone, date
from zoneinfo import ZoneInfo
from forex_study.bars import Bars
from forex_phase5 import BarsView, LookAheadError, Notifier, page_hinkley, sprt, wilson, required_n, ShadowRunner, render_dashboard
from forex_phase5.runner import ScoreBook
from forex_phase5.signals import fix_reversal_signal, decision_time_fix, RULES
from forex_phase5.library import LIB, CONTROL_HYP, tail, frames, score_signal, detect_all
from forex_phase5.feed import feed_status

def make_bars(pair="EURUSD", start=datetime(2026, 12, 14, tzinfo=timezone.utc), minutes=60 * 24 * 3, fn=None):
    t0 = int(start.timestamp() // 60); n = minutes; px = np.full(n, 1.1000)
    if fn:
        for i in range(n): px[i] = fn(i)
    a = {}
    for k in ("o", "h", "l", "c"):
        a["bid_" + k] = px - 0.00005; a["ask_" + k] = px + 0.00005
    return Bars(pair, t0, a)

def bars_with_fix_move(move_pips=-5.0, pair="EURUSD", day=date(2026, 12, 15)):
    u = decision_time_fix(day); start = datetime(2026, 12, 14, tzinfo=timezone.utc); i = int((u - start).total_seconds() // 60)
    def fn(k):
        if k < i - 30: return 1.1000
        if k <= i: return 1.1000 + (k - (i - 30)) / 30 * move_pips * 0.0001   # drift to the fix
        return 1.1000 + move_pips * 0.0001 - (k - i) / 30 * move_pips * 0.0001 * 0.5  # then retrace half
    return make_bars(pair, start, fn=fn), u, i

def test_lookahead_blocked():
    b, u, i = bars_with_fix_move(); v = BarsView(b, u + timedelta(minutes=1))
    v.open(i)
    with pytest.raises(LookAheadError): v.open(i + 5)
    with pytest.raises(LookAheadError): v.ohlc_range(i, i + 10)

def test_signal_calls_reversal():
    b, u, i = bars_with_fix_move(-5.0); s = fix_reversal_signal(BarsView(b, u + timedelta(seconds=5)), date(2026, 12, 15))
    assert s and s["direction"] == "up" and s["pre_move_pips"] < -4.9
    b2, u2, _ = bars_with_fix_move(-2.0); assert fix_reversal_signal(BarsView(b2, u2 + timedelta(seconds=5)), date(2026, 12, 15)) is None

EV_FAR = np.array([10**9])
def _runner(tmp_path, b, clk, start=date(2026, 12, 14), only=("fix_reversal",)):
    n = Notifier(str(tmp_path / "n.jsonl"), console=False, clock=lambda: clk[0])
    return ShadowRunner(str(tmp_path / "r.db"), str(tmp_path / "s.jsonl"), {"EURUSD": b}, n, lambda: clk[0], EV_FAR, seed_from=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "forex_phase2.db"), start=start, only=only)

def test_scan_settle_score_roundtrip(tmp_path):
    b, u, i = bars_with_fix_move(-5.0); clk = [u + timedelta(seconds=5)]; R = _runner(tmp_path, b, clk)
    made = R.scan(clk[0]); assert len(made) == 1 and made[0]["acted_on"] is False
    assert R.scan(clk[0]) == []                         # idempotent
    clk[0] = u + timedelta(minutes=10); assert R.settle(clk[0]) == []   # horizon not over
    clk[0] = u + timedelta(minutes=33); done = R.settle(clk[0]); assert len(done) == 1 and done[0]["hit"] == 1 and done[0]["official"] is True
    assert R.settle(clk[0]) == []
    assert R.integrity() == []

def test_late_logged_is_unofficial(tmp_path):
    b, u, i = bars_with_fix_move(-5.0); clk = [u + timedelta(minutes=40)]; R = _runner(tmp_path, b, clk)
    # logging this long after the event: the ledger refuses nothing, but the score must be flagged unofficial
    R.scan(clk[0]); clk[0] = u + timedelta(minutes=45); done = R.settle(clk[0]); assert done and done[0]["official"] is False

def test_scorebook_tamper_detected(tmp_path):
    s = ScoreBook(str(tmp_path / "s.jsonl"))
    for k in range(3): s.append(dict(prediction_id=f"p{k}", hit=1))
    assert s.verify() == []
    lines = open(s.path).read().splitlines(); r = json.loads(lines[1]); r["hit"] = 0; lines[1] = json.dumps(r, sort_keys=True); open(s.path, "w").write("\n".join(lines) + "\n")
    assert s.verify()

def test_page_hinkley_detects_drop_and_rarely_false_alarms():
    rng = np.random.default_rng(1)
    fa = sum(page_hinkley(rng.random(1000) < 0.53, 0.53)["alarm"] for _ in range(300)) / 300
    assert fa < 0.10                                      # false-alarm share over 1,000 events when nothing changed
    det = [page_hinkley(np.r_[rng.random(300) < 0.53, rng.random(700) < 0.45], 0.53) for _ in range(200)]
    assert np.mean([d["alarm"] for d in det]) > 0.9       # a real drop to 45% is usually caught

def test_sprt_states():
    assert sprt([1] * 60, 0.6)["state"] == "evidence_for_edge"
    assert sprt([0, 1] * 100, 0.6)["state"] == "evidence_for_no_edge"
    assert sprt([1, 0], 0.55)["state"] == "keep_collecting"

def test_wilson_and_required_n():
    lo, hi = wilson(54, 100); assert lo < 0.54 < hi
    assert 600 < required_n(0.55) < 650 and 280 < required_n(0.57) < 330

def test_notifier_and_dashboard(tmp_path):
    b, u, i = bars_with_fix_move(-5.0); clk = [u + timedelta(seconds=5)]; R = _runner(tmp_path, b, clk)
    R.tick(clk[0]); clk[0] = u + timedelta(minutes=33); R.tick(clk[0])
    kinds = {n["kind"] for n in R.n.recent(50)}; assert {"signal", "outcome"} <= kinds
    path = render_dashboard(R, [feed_status(b, clk[0])], clk[0], is_replay=True, path=str(tmp_path / "d.html")); h = open(path).read()
    assert "REPLAY MODE" in h and "Ledgers verified" in h and "<script" not in h

def test_feed_stale_only_when_market_open():
    b = make_bars(); assert feed_status(b, b.t0 * 60 and datetime.fromtimestamp((b.t0 + b.n) * 60 + 3600, tz=timezone.utc)) ["lag_min"] > 0
    sat = datetime(2026, 12, 19, 12, tzinfo=timezone.utc); assert feed_status(b, sat)["stale"] is False


def test_library_is_complete_and_controls_have_own_hypotheses():
    assert len(LIB) == 18 and {r.tier for r in LIB.values()} == {"promising", "unstable", "control"}
    ids = [r.hyp_id for r in LIB.values()]; assert len(set(ids)) == len(ids)
    assert all(h.startswith("T-") for h in CONTROL_HYP.values()) and "fix_reversal" not in CONTROL_HYP

def test_incomplete_higher_timeframe_bars_are_flagged():
    b = make_bars(minutes=60 * 24 * 3, start=datetime(2026, 12, 14, tzinfo=timezone.utc))
    asof = datetime(2026, 12, 15, 10, 40, tzinfo=timezone.utc)                    # mid-hour, mid-M15
    tb, lo = tail(b, asof); B = frames(tb, ("1h", "15min", "4h", "1D"))
    assert bool(B["1h"].complete.iloc[-1]) is False and bool(B["1h"].complete.iloc[-2]) is True
    assert bool(B["15min"].complete.iloc[-1]) is False
    assert bool(B["4h"].complete.iloc[-1]) is False and bool(B["1D"].complete.iloc[-1]) is False
    tb2, _ = tail(b, datetime(2026, 12, 15, 11, 0, tzinfo=timezone.utc)); assert bool(frames(tb2, ("1h",))["1h"].complete.iloc[-1]) is True

def test_window_rule_predicted_before_window_and_scored_after(tmp_path):
    start = datetime(2026, 12, 8, tzinfo=timezone.utc); b = make_bars(start=start, minutes=60 * 24 * 6, fn=lambda k: 1.1000 - max(0, k - (60 * 24 * 4 + 7 * 60)) * 0.00001)
    clk = [datetime(2026, 12, 11, 7, 1, 10, tzinfo=timezone.utc)]; R = _runner(tmp_path, b, clk, start=date(2026, 12, 8), only=("A1_london_home_hours",))   # Friday 02:00 NY + 70 s
    made = [m for m in R.scan(clk[0]) if m["rule"] == "A1_london_home_hours" and m["timestamp_utc"].startswith("2026-12-11")]
    assert len(made) == 1 and made[0]["direction"] == "down" and made[0]["horizon_minutes"] == 180
    assert R.store.get_hypothesis("T-002", 1)["status"] == "PROVISIONAL"

def test_score_kinds():
    b, u, i = bars_with_fix_move(-5.0)
    s = dict(direction="up", index=i, score=dict(kind="open_gap", start=i, h=30, min_abs=1.0))
    assert score_signal(b, s, u + timedelta(minutes=10)) is None
    r = score_signal(b, s, u + timedelta(minutes=32)); assert r["hit"] == 1 and r["gross_pips"] > 2 and r["net_pips"] < r["gross_pips"]    # net is lower by the spread
    s2 = dict(direction="down", index=i, score=dict(kind="open_gap", start=i, h=30, min_abs=1.0)); assert score_signal(b, s2, u + timedelta(minutes=32))["hit"] == 0
    s3 = dict(direction="up", index=i, score=dict(kind="open_gap", start=i, h=30, min_abs=10.0)); r3 = score_signal(b, s3, u + timedelta(minutes=32)); assert r3["hit"] is None and r3["flat"]

def test_multiple_testing_flag(tmp_path):
    b, u, i = bars_with_fix_move(); clk = [u]; R = _runner(tmp_path, b, clk, only=("fix_reversal", "reversal_1500", "fix15"))
    def add(rule, hits, k):
        for j, h in enumerate(hits): R.scores.append(dict(prediction_id=f"{rule}{k}{j}", rule=rule, tier=LIB[rule].tier, family="x", pair="EURUSD", decision_utc=f"2026-12-{(j % 28) + 1:02d}T10:{j % 60:02d}:00Z", direction="up", fw_pips=1.0, gross_pips=1.0, net_pips=0.5, hit=h, official=True, logged_lag_min=1.0, path_result="x", coverage=1.0))
    add("fix_reversal", [1] * 130 + [0] * 70, 1); add("reversal_1500", [1] * 52 + [0] * 48, 2); add("fix15", [1] * 100 + [0] * 100, 3)
    st = R.standings(); assert st["fix_reversal"]["flag"] is True and st["reversal_1500"]["flag"] is False and st["fix15"]["flag"] is False
    assert st["fix_reversal"]["mean_net"] == 0.5

def test_generic_reversal_fires_after_a_large_move_and_calls_the_reversal():
    from forex_phase5.library import detect_generic_reversal
    start = datetime(2026, 11, 2, tzinfo=timezone.utc); spike = datetime(2026, 12, 10, 14, 45, tzinfo=timezone.utc)   # 09:45 NY on Thu 10 Dec
    k0 = int((spike - start).total_seconds() // 60)
    b = make_bars(start=start, minutes=60 * 24 * 40, fn=lambda k: 1.1000 + (0.0010 if k >= k0 else 0.0) + (0.0001 if k % 2 else 0))
    as_of = datetime(2026, 12, 10, 16, tzinfo=timezone.utc)
    out = [s for s in detect_generic_reversal(b, as_of, 1) if s["decision_utc"] == datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)]
    assert len(out) == 1 and out[0]["direction"] == "down" and out[0]["horizon"] == 30

def test_reach_stats_counts_official_scored_events_only():
    from forex_phase5.dashboard import reach_stats
    rows = [dict(rule="a", official=True, hit=1, gross_pips=12.0), dict(rule="a", official=True, hit=0, gross_pips=-30.0), dict(rule="a", official=False, hit=1, gross_pips=60.0), dict(rule="a", official=True, hit=None, gross_pips=0.0)]
    r = reach_stats(rows)["a"]; assert r["n"] == 2 and r["for10"] == 0.5 and r["for25"] == 0 and r["against25"] == 0.5 and r["against50"] == 0

def test_reach_tiers_include_five_pips():
    from forex_phase5.dashboard import reach_stats, REACH
    assert REACH == (5, 10, 25, 50); r = reach_stats([dict(rule="a", official=True, hit=1, gross_pips=6.0)])["a"]; assert r["for5"] == 1.0 and r["for10"] == 0.0

def test_evidence_correction_is_within_group(tmp_path):
    b = make_bars(); clk = [datetime(2026, 12, 16, 12, tzinfo=timezone.utc)]; R = _runner(tmp_path, b, clk, start=date(2026, 12, 14), only=None)
    st = R.standings(); assert len(st) == 18
    assert {v["group"] for k, v in st.items() if v["tier"] == "promising"} == {"confirmatory"} and {v["group"] for k, v in st.items() if v["tier"] != "promising"} == {"exploratory"}
    assert st["fix_reversal"]["group_size"] == 2 and st["generic_reversal"]["group_size"] == 16

def test_settle_survives_the_live_array_sliding_forward(tmp_path):
    """The live bars keep only the last 130 days, so the array start moves every run. A call made earlier must still be scored on its own minutes."""
    from forex_study.bars import Bars
    b, u, i = bars_with_fix_move(-5.0); clk = [u + timedelta(seconds=5)]; R = _runner(tmp_path, b, clk)
    assert len(R.scan(clk[0])) == 1
    shift = 120; b2 = Bars(b.pair, b.t0 + shift, {k: v[shift:] for k, v in b.a.items()}); R.bars["EURUSD"] = b2
    clk[0] = u + timedelta(minutes=33); done = R.settle(clk[0])
    assert len(done) == 1 and done[0]["hit"] == 1 and done[0]["official"] is True and R.integrity() == []

def test_cannot_score_says_why_and_only_escalates_when_it_persists(tmp_path):
    from forex_study.bars import Bars
    b, u, i = bars_with_fix_move(-5.0); clk = [u + timedelta(seconds=5)]; R = _runner(tmp_path, b, clk); assert len(R.scan(clk[0])) == 1
    cut = i + 25; R.bars["EURUSD"] = Bars(b.pair, b.t0, {k: v[:cut] for k, v in b.a.items()})   # feed stops 25 minutes after the decision; the call needs 30
    clk[0] = u + timedelta(minutes=33); assert R.settle(clk[0]) == []
    n = [x for x in R.n.recent(5) if "score" in x["title"]]; assert n and n[0]["kind"] == "info" and "ends at" in n[0]["body"] and "Routine" in n[0]["body"]
    clk[0] = u + timedelta(minutes=120); R.settle(clk[0]); n = [x for x in R.n.recent(5) if "cannot score" in x["title"]]
    assert n and n[0]["kind"] == "integrity" and "Still waiting" in n[0]["body"]

def test_away_pdhl_2100_calls_away_from_nearest_level():
    from forex_phase5.library import detect_away_pdhl_2100
    NYZ = ZoneInfo("America/New_York"); d = date(2026, 12, 15); t17 = datetime(2026, 12, 15, 17, tzinfo=NYZ).astimezone(timezone.utc); u = datetime(2026, 12, 15, 21, tzinfo=NYZ).astimezone(timezone.utc)
    start = datetime(2026, 12, 14, tzinfo=timezone.utc); i17 = int((t17 - start).total_seconds() // 60); i21 = int((u - start).total_seconds() // 60)
    def mk(price_at_21):
        def fn(k):
            if k == i17 - 600: return 1.1050      # prior day's high, 10h before 17:00
            if k == i17 - 300: return 1.0950      # prior day's low
            return price_at_21 if k >= i21 - 5 else 1.1000
        return make_bars(fn=fn)
    for px, want in ((1.1040, "down"), (1.0960, "up")):
        b = mk(px); out = [s for s in detect_away_pdhl_2100(b, u + timedelta(minutes=1), 1) if s["decision_utc"] == u]
        assert len(out) == 1 and out[0]["direction"] == want and out[0]["score"]["len"] == 120 and out[0]["score"]["min_abs"] == 5.0
    assert [s for s in detect_away_pdhl_2100(mk(1.1040), u - timedelta(minutes=5), 1) if s["decision_utc"] == u] == []   # not before 21:00
