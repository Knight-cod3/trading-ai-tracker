import sqlite3, copy, numpy as np, pytest
from datetime import datetime, timezone, timedelta
from forex_phase2 import ResearchStore, RegistryError, ConflictError, classify_outcome
T0=datetime(2026,12,10,16,0,tzinfo=timezone.utc)
class Clock:
    def __init__(s,t): s.t=t
    def __call__(s): return s.t
def hyp(**kw):
    h=dict(hyp_id="H-001",version=1,type="systematic",statement="fix reversal",conditions={"move_pips":">=3"},target_rule="30 min",invalidation_rule="stop",
           status="PROVISIONAL",evidence={"sample_n":3852,"out_of_sample_n":1356,"expectancy_after_costs":{"value":None,"ci_95":None}},modification_log=[])
    h.update(kw); return h
def pred(**kw):
    p=dict(prediction_id="P-1",hyp_id="H-001",hyp_version=1,timestamp_utc="2026-12-10T16:00:00Z",instrument="EURUSD",direction="up",horizon_minutes=30,
           stated_probability=0.53,expected_counterfactual={"type":"target_before_invalidation","reference_price":1.1700,"target_level":1.1710,"invalidation_level":1.1695},
           falsifiers_i_expect_to_see_if_wrong=["price keeps falling 10 pips"],acted_on=False,reason_not_acted="shadow")
    p.update(kw); return p
@pytest.fixture
def S(tmp_path):
    s=ResearchStore(tmp_path/"p2.db",clock=Clock(T0+timedelta(minutes=1))); s.save_hypothesis(hyp()); return s
def bars(hi,lo,cl,n=30):
    f=lambda v:np.full(n,v,float); return dict(high=f(hi),low=f(lo),close=f(cl))
def test_roundtrip_and_idempotent(S):
    assert S.save_prediction(pred())=="inserted"; assert S.save_prediction(pred())=="unchanged"
    with pytest.raises(ConflictError): S.save_prediction(pred(stated_probability=0.6))
def test_append_only_triggers(S):
    S.save_prediction(pred())
    db=sqlite3.connect(S.path)
    for sql in ("UPDATE predictions SET direction='down'","DELETE FROM predictions","INSERT OR REPLACE INTO predictions(prediction_id,hyp_id,hyp_version,timestamp_utc,instrument,direction,horizon_minutes,stated_probability,acted_on,content_json,content_sha256,created_at_utc,chain_sha256) VALUES('P-1','H-001',1,'x','x','up',1,.5,0,'{}','x','x','x')"):
        with pytest.raises(sqlite3.DatabaseError): db.execute(sql)
def test_hypothesis_modification_needs_prediction(S):
    h2=hyp(version=2,conditions={"move_pips":">=6"},modification_log=[{"version":2,"reason":"bigger moves"}])
    with pytest.raises(RegistryError): S.save_hypothesis(h2)
    h2["modification_log"]=[{"version":2,"reason":"bigger moves","prediction_before_test":"hit rate +1 point","expected_improvement":{"metric":"hit_rate","amount":0.01}}]
    assert S.save_hypothesis(h2)=="inserted"
def test_version_gaps_and_status_only_change(S):
    with pytest.raises(RegistryError): S.save_hypothesis(hyp(version=3,modification_log=[{"version":3,"reason":"x"}]))
    assert S.save_hypothesis(hyp(version=2,status="REGIME_UNSTABLE",modification_log=[{"version":2,"reason":"decay seen in 2024-25"}]))=="inserted"
def test_validated_must_be_earned(S):
    with pytest.raises(RegistryError): S.save_hypothesis(hyp(version=2,status="VALIDATED",modification_log=[{"version":2,"reason":"x"}]))
    ok=hyp(version=2,status="VALIDATED",preregistration_ids=["F12"],evidence={"sample_n":300,"out_of_sample_n":100,"expectancy_after_costs":{"value":.1,"ci_95":[.02,.2]}},modification_log=[{"version":2,"reason":"passed gauntlet"}])
    assert S.save_hypothesis(ok)=="inserted"
def test_retired_blocks_predictions_and_edits(S):
    S.save_hypothesis(hyp(version=2,status="RETIRED",modification_log=[{"version":2,"reason":"failed"}]))
    with pytest.raises(RegistryError): S.save_prediction(pred(hyp_version=2))
    with pytest.raises(RegistryError): S.save_hypothesis(hyp(version=3,status="PROVISIONAL",modification_log=[{"version":3,"reason":"revive"}]))
def test_prediction_rules(S):
    with pytest.raises(RegistryError): S.save_prediction(pred(stated_probability=1.2))
    with pytest.raises(RegistryError): S.save_prediction(pred(timestamp_utc="2026-12-11T16:00:00Z"))   # future
    with pytest.raises(RegistryError): S.save_prediction(pred(direction="down"))                         # levels inconsistent
    with pytest.raises(RegistryError): S.save_prediction(pred(falsifiers_i_expect_to_see_if_wrong=[]))
    with pytest.raises(RegistryError): S.save_prediction(pred(reason_not_acted=""))
def test_insufficient_evidence_gate(tmp_path):
    s=ResearchStore(tmp_path/"x.db",clock=Clock(T0+timedelta(minutes=1))); s.save_hypothesis(hyp(evidence={"sample_n":10,"out_of_sample_n":0,"expectancy_after_costs":{}}))
    with pytest.raises(RegistryError): s.save_prediction(pred(acted_on=True,reason_not_acted=None))
    assert s.save_prediction(pred())=="inserted"
def test_outcome_not_before_horizon(tmp_path):
    clk=Clock(T0+timedelta(minutes=1)); s=ResearchStore(tmp_path/"y.db",clock=clk); s.save_hypothesis(hyp()); s.save_prediction(pred())
    with pytest.raises(RegistryError): s.record_outcome("P-1",bars(1.171,1.17,1.1705),1e-4)
    clk.t=T0+timedelta(minutes=31)
    o=s.record_outcome("P-1",bars(1.1711,1.1699,1.1705),1e-4); assert o["result"]=="confirmation" and abs(o["realized_r_multiple_gross"]-2.0)<1e-6
    with pytest.raises(RegistryError): s.record_outcome("P-1",bars(1.1711,1.1699,1.1705),1e-4)
def test_classification_rules():
    cf=pred()["expected_counterfactual"]
    assert classify_outcome(cf,"up",bars(1.1711,1.1699,1.1705),30,1e-4)["result"]=="confirmation"
    assert classify_outcome(cf,"up",bars(1.1705,1.1694,1.1698),30,1e-4)["result"]=="falsification"
    assert classify_outcome(cf,"up",bars(1.1705,1.1698,1.1702),30,1e-4)["result"]=="ambiguous"
    assert classify_outcome(cf,"up",bars(1.1711,1.1694,1.1702),30,1e-4)["result"]=="falsification"      # same minute -> falsification
    cfd={"type":"target_before_invalidation","reference_price":1.17,"target_level":1.169,"invalidation_level":1.1705}
    assert classify_outcome(cfd,"down",bars(1.1703,1.1689,1.1695),30,1e-4)["result"]=="confirmation"
    cfn={"type":"stay_within","reference_price":1.17,"band_pips":5}
    assert classify_outcome(cfn,"neutral",bars(1.1704,1.1696,1.17),30,1e-4)["result"]=="confirmation"
    assert classify_outcome(cfn,"neutral",bars(1.1706,1.1696,1.17),30,1e-4)["result"]=="falsification"
def test_calibration_and_shadow(tmp_path):
    clk=Clock(T0+timedelta(minutes=1)); s=ResearchStore(tmp_path/"z.db",clock=clk); s.save_hypothesis(hyp())
    for i,(sp,hi) in enumerate([(0.6,1.1711),(0.6,1.1711),(0.6,1.1705),(0.4,1.1705)]):
        s.save_prediction(pred(prediction_id=f"P-{i}",stated_probability=sp))
    clk.t=T0+timedelta(minutes=40)
    for i,(sp,hi) in enumerate([(0.6,1.1711),(0.6,1.1711),(0.6,1.1705),(0.4,1.1705)]): s.record_outcome(f"P-{i}",bars(hi,1.1698,1.1702),1e-4)
    r=s.calibration_report(); assert r["n"]==4 and abs(r["brier"]-((0.4**2+0.4**2+0.6**2+0.4**2)/4))<1e-9
    assert any(b["n"]==3 and abs(b["realised"]-2/3)<1e-9 for b in r["buckets"]); assert s.shadow_vs_acted()["shadow"]["n"]==4
def test_integrity_detects_tamper(S):
    S.save_prediction(pred()); assert S.verify_integrity()==[]
    db=sqlite3.connect(S.path); db.execute("DROP TRIGGER predictions_no_update"); db.execute("UPDATE predictions SET direction='down'"); db.commit(); db.close()
    probs=S.verify_integrity(); assert any("missing predictions_no_update" in p for p in probs) and any("differs from hashed content" in p for p in probs)
