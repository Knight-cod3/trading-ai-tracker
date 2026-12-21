"""Alert formatter (spec L10): an alert without evidence, probability, invalidation and caveat is not sent. Wording is observation-only: this is a shadow record, not a recommendation."""
from __future__ import annotations
class AlertRefused(ValueError): pass
def format_alert(pred: dict, standing: dict | None, stage: str = "SHADOW", extra_caveats=()):
    """pred = prediction dict from the ledger; standing = the rule's current standings entry (n, rate, ci, claimed, tier)."""
    miss = [k for k in ("rule", "instrument", "direction", "stated_probability", "expected_counterfactual", "falsifiers_i_expect_to_see_if_wrong") if not pred.get(k)]
    if miss: raise AlertRefused(f"missing required fields: {', '.join(miss)}")
    cf = pred["expected_counterfactual"]
    if cf.get("target_level") is None or cf.get("invalidation_level") is None: raise AlertRefused("no target/invalidation level")
    n = standing["n"] if standing else 0; cav = list(extra_caveats)
    if n < 300: cav.append(f"only {n} scored live events so far (below 300)")
    if standing and standing.get("tier") != "promising": cav.append("this rule failed its historical test and is tracked as a control")
    cav.append("direction only: no after-cost edge has been shown")
    ci = "n/a" if not standing or not n else f"{standing['ci'][0]:.0%}-{standing['ci'][1]:.0%}"
    obs = "n/a" if not standing or not n else f"{standing['rate']:.1%}"
    return "\n".join([f"{pred['instrument']} · {pred['rule']} · {pred['direction'].upper()}  [{stage} - observation only, not a trade recommendation]",
        f"Stated probability {pred['stated_probability']:.0%} · live record {obs} over {n} events (95% range {ci})",
        f"Reference {cf['reference_price']:.5f} · would be wrong beyond {cf['invalidation_level']:.5f} · secondary target {cf['target_level']:.5f} · horizon {pred['horizon_minutes']} min",
        f"Would be proven wrong by: {pred['falsifiers_i_expect_to_see_if_wrong'][0]}", "Caveats: " + "; ".join(cav)])
