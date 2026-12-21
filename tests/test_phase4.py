import sqlite3, copy, pytest
from datetime import datetime, timezone
from forex_phase4 import baseline_attribution, validate_attribution, skeptical_review, cost_check, Phase4Store
from forex_phase4.attribution import noise_probability
from forex_phase4.skeptic import required_hit_rate
from forex_phase4.db import QueueError
CF={"type":"target_before_invalidation","reference_price":1.17,"target_level":1.171,"invalidation_level":1.1695}
PRED=dict(prediction_id="P-9",hyp_id="H-1",hyp_version=1,timestamp_utc="2026-12-10T16:00:00.000000Z",stated_probability=0.55,expected_counterfactual=CF,
          falsifiers_i_expect_to_see_if_wrong=["x"],conditions_confirmed=["move>=3"],evidence_snapshot_id="S-1")
OUT=dict(result="confirmation",was_horizon_clean=True)
HYP=dict(hyp_id="H-1",status="PROVISIONAL",evidence={"sample_n":3852,"out_of_sample_n":1356,"expectancy_after_costs":{"value":None,"ci_95":None}})
def good():
    a=baseline_attribution(PRED,OUT,HYP); return a
def test_noise_probability_gamblers_ruin():
    assert abs(noise_probability(CF,"confirmation")-5/15)<1e-9 and abs(noise_probability(CF,"falsification")-10/15)<1e-9; assert noise_probability(CF,"ambiguous")==1.0
    assert noise_probability({"type":"stay_within","reference_price":1,"band_pips":5},"confirmation") is None
def test_baseline_is_valid_and_modest():
    a=good(); assert validate_attribution(a,PRED,OUT)==[]; assert a["hypothesis_status_recommendation"]=="unchanged" and a["attribution_decomposition"] is None and a["credits_win_to_hypothesis"] is False
    assert a["decision_quality"]=="good"
def test_decision_quality_poor_when_process_broken():
    p=dict(PRED,falsifiers_i_expect_to_see_if_wrong=[],conditions_confirmed=[]); assert baseline_attribution(p,OUT,HYP)["decision_quality"]=="poor"
def test_validator_hard_refusals():
    a=good(); bad=lambda **k: validate_attribution({**a,**k},PRED,OUT)
    assert any("credit a win" in x for x in bad(credits_win_to_hypothesis=True,probability_outcome_was_noise=0.8))
    assert any("sum to 1" in x for x in bad(attribution_decomposition={"regime":.5,"residual_unexplained":.2}))
    assert any("residual below" in x for x in bad(attribution_decomposition={"regime":.95,"residual_unexplained":.05}))
    assert bad(attribution_decomposition={"regime":.6,"hypothesis":.2,"residual_unexplained":.2})==[]
    assert any("0.7" in x for x in bad(primary_cause_confidence=0.8)); assert bad(primary_cause_confidence=0.8,pre_registered_falsifiers_observed=["f"])==[]
    assert any("decision engine" in x for x in bad(modifies_decision_engine=True))
    assert any("falsifiable" in x for x in bad(proposed_modification={"target":"filter","text":"add volatility filter"},hypothesis_status_recommendation="propose_modification"))
    ok=bad(proposed_modification={"target":"filter","expected_improvement":{"metric":"hit_rate","amount":0.01,"n_events_to_test":300}},hypothesis_status_recommendation="propose_modification"); assert ok==[]
    assert any("status recommendation" in x for x in bad(hypothesis_status_recommendation="validate"))
    assert any("hindsight" in x for x in bad(self_critique="In hindsight this was obviously going to work, so the idea is fine and strong."))
    assert any("contradicts" in x for x in bad(was_confirmation_definition_met=False))
    assert any("self_critique too short" in x for x in bad(self_critique="meh"))
def test_citations_must_predate_prediction():
    a=good(); seen=[]; ok=lambda cid,t: (seen.append(cid) or cid!="news-later"); assert validate_attribution(a,PRED,OUT,cite_ok=ok)==[]
    a2={**a,"evidence_cited":["P-9","news-later"]}; assert any("postdates" in x for x in validate_attribution(a2,PRED,OUT,cite_ok=ok))
def test_skeptic_flags():
    h=dict(HYP,evidence={**HYP["evidence"],"search_burden_trials":70}); g=dict(value=0.537,oos=0.5276,by_year={2020:.57,2021:.59,2022:.515,2023:.508,2024:.507,2025:.505,2026:.576},year_share_above_null=1.0)
    r=skeptical_review(h,g,mean_gross_pips=0.56,round_trip_cost_pips=1.0); issues=[o["issue"] for o in r["objections"]]
    assert "No after-cost expectancy" in issues and "Average gross move is below the round-trip cost" in issues and "Chosen from many tests" in issues and "Effect is fading" in issues and "Small edge" in issues
    assert r["stance"]=="do not rely on this"
def test_cost_math():
    assert abs(required_hit_rate(20,1.0)-0.525)<1e-9; c=cost_check(0.54,20,1.0); assert c["covers_costs"] and abs(c["net_edge_pips_per_trade"]-0.6)<1e-9
    assert not cost_check(0.51,10,1.0)["covers_costs"]
@pytest.fixture
def S(tmp_path): return Phase4Store(tmp_path/"p4.db",clock=lambda: datetime(2026,12,19,tzinfo=timezone.utc))
def test_kb_rungs(S):
    c=dict(claim_id="C-1",version=1,source_type="educator_claim",statement="Supply and demand zones are very high probability",rung="anecdote_or_demonstration",provenance="ImanTrading S&D 15:35")
    assert S.save_claim(c)=="inserted"
    with pytest.raises(ValueError): S.save_claim(dict(c,claim_id="C-2",rung="out_of_sample_or_live_net_of_costs"))
    with pytest.raises(ValueError): S.save_claim(dict(c,claim_id="C-3",rung="made_up"))
    assert S.search_claims("supply demand zones")[0]["claim_id"]=="C-1"
def test_queue_rules(S):
    reg=[("H-3","REGIME_UNSTABLE","Supply demand zone first return bounces M15")]
    eff={"metric":"hit_rate","amount":0.02,"comparison":"vs 50% null"}
    with pytest.raises(QueueError): S.submit_idea("I-1","new idea","why","llm",{"metric":"hit_rate"})
    assert S.submit_idea("I-1","Fade moves into weekly pivot levels","literature","llm",eff,reg)=="inserted"; assert S.queue_state("I-1")=="PENDING_HUMAN_REVIEW"
    S.submit_idea("I-2","Supply demand zone first return bounce M15","dup","llm",eff,reg); assert S.queue_state("I-2")=="DUPLICATE_FLAGGED"
    with pytest.raises(QueueError): S.advance("I-1","APPROVED","llm","go")
    S.advance("I-1","APPROVED","human","ok")
    with pytest.raises(QueueError): S.advance("I-1","PREREGISTERED","human","need id")
    S.advance("I-1","PREREGISTERED","human","locked",prereg_id="F13"); assert S.queue_state("I-1")=="PREREGISTERED"
    with pytest.raises(QueueError): S.advance("I-1","REJECTED","human","too late")
    assert S.search_burden()==2 and S.pending()==["I-2"]
def test_integrity_and_append_only(S):
    S.submit_idea("I-1","idea one","why","human",{"metric":"m","amount":1,"comparison":"c"}); assert S.verify_integrity()==[]
    db=sqlite3.connect(S.path)
    with pytest.raises(sqlite3.DatabaseError): db.execute("UPDATE queue_events SET state='APPROVED'")
    db.execute("DROP TRIGGER queue_events_no_delete"); db.execute("DELETE FROM queue_events"); db.commit(); db.close(); assert any("missing" in p for p in S.verify_integrity())
