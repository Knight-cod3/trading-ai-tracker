"""Skeptical evaluator: objections generated from the evidence itself, each with what would change the verdict."""
def required_hit_rate(bracket_pips, cost_pips):
    """Symmetric 1:1 bracket of `bracket_pips` with a round-trip cost: break-even hit rate = 0.5 + cost / (2 * bracket)."""
    return 0.5 + cost_pips / (2.0 * bracket_pips)
def cost_check(hit_rate, bracket_pips, cost_pips):
    be = required_hit_rate(bracket_pips, cost_pips); edge = (2 * hit_rate - 1) * bracket_pips
    return dict(break_even_hit_rate=be, gross_edge_pips_per_trade=edge, net_edge_pips_per_trade=edge - cost_pips, covers_costs=hit_rate > be)

def skeptical_review(hyp: dict, gauntlet: dict | None = None, mean_gross_pips: float | None = None, round_trip_cost_pips: float | None = None) -> dict:
    ev = hyp["evidence"]; O = []
    def add(issue, sev, why, change): O.append(dict(issue=issue, severity=sev, why=why, would_change_my_mind=change))
    if (ev.get("expectancy_after_costs") or {}).get("value") is None:
        add("No after-cost expectancy", "high", "Only direction (hit rate at zero cost) was measured; a hit rate above 50% can still lose money after spread and slippage.", "A measured after-cost expectancy with a confidence interval above zero, on unseen data.")
    if mean_gross_pips is not None and round_trip_cost_pips is not None and mean_gross_pips <= round_trip_cost_pips:
        add("Average gross move is below the round-trip cost", "high", f"Mean gross edge {mean_gross_pips:.2f} pips vs cost {round_trip_cost_pips:.2f} pips: negative after costs.", "A larger average edge per trade (bigger moves, better entry) or lower costs.")
    if ev.get("search_burden_trials", 0) >= 20:
        add("Chosen from many tests", "medium", f"The idea was one of about {ev['search_burden_trials']} tried; the best of that many useless ideas still looks significant.", "A pass on data that did not exist when it was chosen (live shadow results).")
    if ev.get("out_of_sample_n", 0) < 100:
        add("Too little out-of-sample evidence", "high", f"Only {ev.get('out_of_sample_n', 0)} out-of-sample events.", "At least 100 clean out-of-sample events with the same result.")
    if gauntlet:
        by = gauntlet.get("by_year") or {}; ys = sorted(by)
        if len(ys) >= 4:
            early = sum(by[y] for y in ys[:2]) / 2; late = sum(by[y] for y in ys[-2:]) / 2
            if early - late > 0.02: add("Effect is fading", "high", f"First two years {early:.3f} vs last two years {late:.3f}.", "Recent-period results back near the early level, or a reason the effect is regime-bound.")
        if gauntlet["value"] - 0.5 < 0.05: add("Small edge", "medium", f"Hit rate {gauntlet["value"]:.3f} is within 5 points of a coin flip; small mis-measurements or costs erase it.", "A larger or more stable edge.")
        if gauntlet["year_share_above_null"] < 1.0: add("Not positive every year", "medium", f"{gauntlet['year_share_above_null']:.0%} of years above the null.", "Positive in all or nearly all new years.")
        if gauntlet.get("oos") is not None and gauntlet["oos"] <= 0.5: add("No out-of-sample effect", "high", f"Out-of-sample value {gauntlet['oos']:.3f}.", "Out-of-sample value clearly above the null.")
        add("Discovery and confirmation overlap", "medium", "The out-of-sample period may have been seen during discovery or variant selection; it is only as independent as the process was.", "Forward results logged in the shadow book before outcomes are known.")
    sev = [o["severity"] for o in O]
    stance = "do not rely on this" if sev.count("high") >= 2 else ("watch only; treat as unproven" if "high" in sev else "supported so far, with caveats")
    return dict(hyp_id=hyp["hyp_id"], status=hyp["status"], stance=stance, objections=O, note="Generated from the stored evidence; it argues against the idea on purpose.")
