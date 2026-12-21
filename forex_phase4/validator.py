"""Hard refusal conditions for any attribution (baseline or LLM-written)."""
import re
HINDSIGHT = re.compile(r"\b(should have|could have|would have|obviously|clearly|in hindsight|looking back|as expected|predictably|of course|knew it|it was always|inevitabl)", re.I)
QUALITY = {"decision_quality": {"good", "neutral", "poor"}, "outcome_quality": {"lucky", "deserved", "unlucky", "uninformative"}}
STATUS_REC = {"unchanged", "flag_for_review", "propose_modification"}

def _strings(x):
    if isinstance(x, str): yield x
    elif isinstance(x, dict):
        for v in x.values(): yield from _strings(v)
    elif isinstance(x, (list, tuple)):
        for v in x: yield from _strings(v)

def validate_attribution(att: dict, pred: dict, outcome: dict, cite_ok=None) -> list[str]:
    """Return a list of problems (empty = acceptable). cite_ok(id, not_after_iso) -> bool checks that a cited record exists and predates the prediction."""
    P = []
    for k in ("attribution_id", "prediction_id", "decision_quality", "outcome_quality", "was_confirmation_definition_met", "probability_outcome_was_noise",
              "evidence_cited", "hypothesis_status_recommendation", "self_critique", "model_inference_disclaimer"):
        if k not in att: P.append(f"missing field {k}")
    if P: return P
    if att["prediction_id"] != pred["prediction_id"]: P.append("attribution refers to a different prediction")
    for k, allowed in QUALITY.items():
        if att[k] not in allowed: P.append(f"{k} must be one of {sorted(allowed)}")
    if att["was_confirmation_definition_met"] != (outcome["result"] == "confirmation"): P.append("was_confirmation_definition_met contradicts the mechanical outcome")
    if att["hypothesis_status_recommendation"] not in STATUS_REC: P.append(f"status recommendation must be one of {sorted(STATUS_REC)} (single outcomes cannot validate or retire anything)")
    pn = att["probability_outcome_was_noise"]
    if pn is not None and not 0 <= pn <= 1: P.append("probability_outcome_was_noise must be within [0,1]")
    high_noise = pn is None or pn > 0.5
    if att.get("credits_win_to_hypothesis") and (high_noise or outcome["result"] != "confirmation"): P.append("cannot credit a win to the hypothesis when the outcome is likely noise (or not a win)")
    d = att.get("attribution_decomposition")
    if d:
        tot = sum(d.values())
        if abs(tot - 1) > 0.01: P.append(f"decomposition must sum to 1 (got {tot:.3f})")
        if d.get("residual_unexplained", 0) < 0.10: P.append("residual below 10%: a small residual is a red flag, not a success")
    if att.get("primary_cause_confidence", 0) > 0.7 and not att.get("pre_registered_falsifiers_observed"): P.append("cause confidence above 0.7 requires a pre-registered falsifier to have been directly observed")
    m = att.get("proposed_modification")
    if att.get("modifies_decision_engine") or (isinstance(m, dict) and m.get("target") == "decision_engine"): P.append("an attribution may never modify the decision engine")
    if m:
        imp = m.get("expected_improvement") if isinstance(m, dict) else None
        if not isinstance(imp, dict) or not all(imp.get(k) is not None for k in ("metric", "amount", "n_events_to_test")): P.append("proposed modification needs a falsifiable expected_improvement {metric, amount, n_events_to_test}")
        if att["hypothesis_status_recommendation"] != "propose_modification": P.append("a proposed modification requires the status recommendation propose_modification")
    if len(att["self_critique"].strip()) < 40: P.append("self_critique too short: state the strongest reason the proposal or credit is wrong")
    if not att["evidence_cited"]: P.append("evidence_cited is empty")
    elif cite_ok:
        for c in att["evidence_cited"]:
            if not cite_ok(c, pred["timestamp_utc"]): P.append(f"citation {c} is unknown or postdates the prediction snapshot (no hindsight)")
    for s in _strings({k: v for k, v in att.items() if k not in ("decision_quality_checks",)}):
        mm = HINDSIGHT.search(s)
        if mm: P.append(f"hindsight language: '{mm.group(0)}'"); break
    return P
