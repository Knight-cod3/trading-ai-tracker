import sys, os, json, numpy as np, pandas as pd, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime, timedelta, timezone
from forex_phase6 import *
from forex_phase6.stages import MIN_DAYS_IN_STAGE

def rows(n=400, rate=0.56, net=0.6, days=200, seed=0, official=True):
    rng = np.random.default_rng(seed); out = []
    for k in range(n):
        d = pd.Timestamp("2027-01-04") + pd.Timedelta(days=int(k * days / n)); out.append(dict(rule="r", decision_utc=d.strftime("%Y-%m-%dT10:00:00Z"), hit=int(rng.random() < rate), official=official, net_pips=float(rng.normal(net, 3)), book="paper"))
    return out

def test_good_rule_passes_every_gate_and_noise_does_not():
    good = evaluate_rule(rows(1200, 0.58, 0.8, 400), 0.55, rc_p=0.01); assert good["all_pass"], good["verdict"]
    noise = evaluate_rule(rows(1200, 0.50, -0.5, 400), 0.55, rc_p=0.6); assert not noise["all_pass"] and "Beats 50% on its own" in noise["verdict"]

def test_each_gate_can_fail_alone():
    base = rows(1200, 0.58, 0.8, 400)
    assert not evaluate_rule(base[:100], 0.55, 0.01)["all_pass"]                                  # too few events/days
    assert not evaluate_rule(base, 0.70, 0.01)["all_pass"]                                        # overconfident claim -> dishonest probability
    assert not evaluate_rule(base, 0.55, None)["all_pass"]                                        # no reality-check result
    assert not evaluate_rule(base, 0.55, 0.01, drift_alarm=True)["all_pass"]
    assert not evaluate_rule(rows(1200, 0.58, -0.4, 400), 0.55, 0.01)["all_pass"]                 # direction right, money wrong
    assert not evaluate_rule(rows(1200, 0.58, 0.8, 400, official=False), 0.55, 0.01)["all_pass"]  # logged late

def test_reality_check_controls_for_many_rules():
    rng = np.random.default_rng(3); days = pd.date_range("2027-01-01", periods=400).strftime("%Y-%m-%d")
    noise = {f"r{i}": pd.Series(rng.normal(0, 0.5, 400), index=days) for i in range(30)}
    assert reality_check(noise)["p"] > 0.05                                                       # best of 30 noise rules is not significant
    noise["real"] = pd.Series(rng.normal(0.12, 0.5, 400), index=days); assert reality_check(noise)["p"] < 0.05 and reality_check(noise)["best"] == "real"
    assert reality_check({"a": pd.Series([0.1], index=["2027-01-01"])})["p"] is None

def test_stage_ledger_rules(tmp_path):
    t = [datetime(2027, 1, 1, tzinfo=timezone.utc)]; L = StageLedger(str(tmp_path / "s.jsonl"), clock=lambda: t[0]); L.register("r")
    ok = dict(all_pass=True, gates=[]); bad = dict(all_pass=False, gates=[])
    with pytest.raises(StageError): L.move("r", "OBSERVATION_LIVE", "analysis", "x" * 30, ok)                 # not a human
    with pytest.raises(StageError): L.move("r", "OBSERVATION_LIVE", "human", "x" * 30, ok)                    # too early
    t[0] += timedelta(days=MIN_DAYS_IN_STAGE + 1)
    with pytest.raises(StageError): L.move("r", "OBSERVATION_LIVE", "human", "x" * 30, bad)                   # failing evidence
    with pytest.raises(StageError): L.move("r", "OBSERVATION_LIVE", "human", "short", ok)                     # no rationale
    with pytest.raises(StageError): L.move("r", "CANDIDATE", "human", "x" * 30, ok)                           # skipping a stage
    L.move("r", "OBSERVATION_LIVE", "human", "passed all gates after 3 months shadow", ok); assert L.state("r")[0] == "OBSERVATION_LIVE"
    assert L.log.rows()[-1]["book"] == "live_observation"
    with pytest.raises(StageError): L.assert_not_pooled([dict(book="paper"), dict(book="live_observation")])
    L.move("r", "RETIRED", "human", "edge disappeared in live observation", None)
    with pytest.raises(StageError): L.move("r", "CANDIDATE", "human", "x" * 30, ok)                           # retired is final
    assert L.verify() == []

def test_killswitch(tmp_path):
    k = KillSwitch(str(tmp_path / "HALT"), str(tmp_path / "k.jsonl"), drawdown_pips=50)
    assert k.check([dict(pair="EURUSD", stale=False)], -10) == [] and not k.halted()
    assert k.check([dict(pair="EURUSD", stale=True)]) and k.halted()
    with pytest.raises(PermissionError): k.resume("analysis", "all good now")
    k.resume("human", "feed restored and verified"); assert not k.halted()
    assert k.check([], -60) and k.halted() and k.log.verify() == []

def test_alert_refuses_incomplete_and_states_caveats():
    pred = dict(rule="fix_reversal", instrument="EURUSD", direction="up", stated_probability=0.53, horizon_minutes=30, expected_counterfactual=dict(reference_price=1.1, target_level=1.1003, invalidation_level=1.0997), falsifiers_i_expect_to_see_if_wrong=["hit rate not above 50%"])
    txt = format_alert(pred, dict(n=40, rate=0.55, ci=(0.4, 0.69), tier="promising")); assert "observation only" in txt and "below 300" in txt and "no after-cost edge" in txt and "proven wrong" in txt
    with pytest.raises(AlertRefused): format_alert({**pred, "falsifiers_i_expect_to_see_if_wrong": []}, None)
    with pytest.raises(AlertRefused): format_alert({**pred, "expected_counterfactual": dict(reference_price=1.1)}, None)

def test_overrides_need_rationale_and_chain(tmp_path):
    o = OverrideLog(str(tmp_path / "o.jsonl")); o.record("r", "p1", "PASS", "news risk too high today")
    with pytest.raises(ValueError): o.record("r", "p2", "TAKE", "")
    with pytest.raises(ValueError): o.record("r", "p2", "BUY", "valid rationale here"); assert o.verify() == []

def test_nightly_review_text():
    st = {"r": dict(label="Rule R", n=50, rate=0.54, ci=(0.4, 0.68), claimed=0.53, ph=dict(alarm=False))}
    txt = nightly_review([dict(decision_utc="2027-01-04T10:00:00Z", rule="r", pair="EURUSD", direction="up", hit=1, fw_pips=2.0)], st, {"r": dict(verdict="not eligible: Enough history")}, [], datetime(2027, 1, 4, 22, tzinfo=timezone.utc), False)
    assert "Session review 2027-01-04" in txt and "claimed 53%" in txt and "not eligible" in txt
