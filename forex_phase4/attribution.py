"""Deterministic baseline attribution. It states only what can be computed; it never invents a causal decomposition."""
from __future__ import annotations
import numpy as np

def noise_probability(cf, result):
    """P(a zero-skill, driftless price produces this result class): for a target/stop bracket, hit target first = S/(S+T) (gambler's ruin), stop first = T/(S+T).
    Ambiguous = 1.0 (uninformative). Returns None when it cannot be computed (neutral band rules)."""
    if result == "ambiguous": return 1.0
    if cf.get("type") != "target_before_invalidation": return None
    S = abs(cf["reference_price"] - cf["invalidation_level"]); T = abs(cf["target_level"] - cf["reference_price"])
    return float(S / (S + T)) if result == "confirmation" else float(T / (S + T))

def baseline_attribution(pred: dict, outcome: dict, hyp: dict, ctx: dict | None = None) -> dict:
    ctx = ctx or {}; cf = pred["expected_counterfactual"]; res = outcome["result"]; pn = noise_probability(cf, res); sp = pred["stated_probability"]
    ev = hyp["evidence"]; checks = {
        "falsifiers_stated_in_advance": bool(pred.get("falsifiers_i_expect_to_see_if_wrong")),
        "hypothesis_has_evidence": ev.get("sample_n", 0) >= 30 and ev.get("out_of_sample_n", 0) >= 1,
        "conditions_recorded": bool(pred.get("conditions_confirmed")),
        "horizon_clean": bool(outcome.get("was_horizon_clean", False))}
    if ctx.get("historical_hit_rate") is not None: checks["stated_probability_near_history"] = abs(sp - ctx["historical_hit_rate"]) <= 0.05
    fails = sum(not v for v in checks.values()); dq = "good" if fails == 0 else ("poor" if fails >= 2 else "neutral")
    if res == "confirmation" and sp < 0.5: oq = "lucky"
    elif res == "falsification" and sp > 0.6: oq = "unlucky"
    elif pn is not None and pn < 0.3 and ((res == "confirmation" and sp >= 0.5) or (res == "falsification" and sp <= 0.5)): oq = "deserved"
    else: oq = "uninformative"
    pnote = "not computable for this rule type; treated as high" if pn is None else f"{pn:.0%} chance a zero-skill, driftless price gives this result"
    return dict(attribution_id="A-" + pred["prediction_id"].split("P-", 1)[-1], prediction_id=pred["prediction_id"], source="baseline",
        decision_quality=dq, decision_quality_checks=checks, outcome_quality=oq, attribution_decomposition=None,
        decomposition_note="No causal decomposition is computed without a market model; an LLM may supply one, which must pass validate_attribution.",
        was_confirmation_definition_met=(res == "confirmation"), pre_registered_falsifiers_observed=[], probability_outcome_was_noise=pn, noise_note=pnote,
        evidence_cited=[x for x in (pred["prediction_id"], pred.get("evidence_snapshot_id")) if x], hypothesis_status_recommendation="unchanged",
        status_reason="A single outcome cannot support or refute a hypothesis; status changes come only from the Phase 3 gauntlet on many events.",
        credits_win_to_hypothesis=False, proposed_modification=None,
        self_critique=f"The most likely explanation of this single {res} is chance ({pnote}); crediting or blaming the hypothesis would be a story, not evidence.",
        model_inference_disclaimer="Baseline attribution: arithmetic on the pre-registered counterfactual only. No causal claim is made.")
