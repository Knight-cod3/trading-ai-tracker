"""Seed the Phase 4 knowledge base and idea queue, and run the skeptical evaluator on the two live hypotheses. Writes results/phase4_report.md"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from forex_phase2 import ResearchStore
from forex_phase3 import evaluate_hypothesis
from forex_phase4 import Phase4Store, skeptical_review, baseline_attribution, validate_attribution, cost_check
db = "forex_phase4.db"
if os.path.exists(db): os.remove(db)
S4 = Phase4Store(db); S2 = ResearchStore("forex_phase2.db")
SRC = "ImanTrading analysis report (transcript-only; charts not verified)"
E = lambda cid, st, rung, prov, tags, tested, verdict: dict(claim_id=cid, version=1, source_type="educator_claim", statement=st, rung=rung, provenance=prov, tags=tags, tested_by=tested, our_verdict=verdict)
claims = [
 E("C-001", "Supply and demand zones (rally-base-drop / drop-base-rally): when price returns to a fresh zone it is likely to reverse; flag and pennant patterns are very high probability", "anecdote_or_demonstration", f"S&D presentation 7:16-8:22, 15:35; {SRC}", ["supply", "demand", "zone", "reversal"], ["H-003", "F11-M1"], "Zone-return bounce 51.4% overall, 52-53% in 2020-23 fading to ~50% in 2024-25. Real but tiny and decaying; 'very high probability' is not supported."),
 E("C-002", "The faster price leaves a zone, the stronger it is; the faster it returns, the stronger the reversal", "anecdote_or_demonstration", f"S&D presentation 18:53-20:56; {SRC}", ["zone", "strength"], [], "Untested: our zone test used one departure size (1.5 ATR). Queued as an idea (I-004)."),
 E("C-003", "In consolidation, expect price to keep doing what it has been doing; enter at the edges", "anecdote_or_demonstration", f"Categorical trading 3:10, 3:58-4:20; {SRC}", ["consolidation", "fade", "edges"], ["F11-M2"], "Edge fade in choppy conditions: 50.3% (p=0.41). No edge."),
 E("C-004", "In directional conditions, target new areas and keep the stop on the pullback side", "anecdote_or_demonstration", f"Categorical trading 2:09-2:33, 6:09-6:33; {SRC}", ["direction", "follow-through"], ["F11-M3"], "Follow-through after a small pullback in directional conditions: 50.8% (p=0.10). No edge."),
 E("C-005", "Contrarian entries (shorting pops, buying dips) work in chop and not in directional moves", "anecdote_or_demonstration", f"Super scalping 14:33-14:50; {SRC}", ["contrarian", "chop"], ["F11-M2", "F11-M3"], "Not supported on our FX windows: fading edges in chop 50.3%, following direction 50.8%."),
 E("C-006", "The index loves breaking recent highs and lows by a few points before coming back", "anecdote_or_demonstration", f"Super scalping 7:22; {SRC}", ["sweep", "stop run", "overshoot"], [], "Stated for NASDAQ futures, not FX. Our Asian-range sweep and stop-run overshoot checks (development data only) showed no edge in EURUSD/GBPUSD/USDJPY."),
 E("C-007", "A 1:2 trade needs a win rate of one third", "anecdote_or_demonstration", f"S&D presentation 4:46-5:30; {SRC}", ["risk reward", "break-even"], [], "Arithmetic correct before costs (break-even = 1/(1+R)); costs raise it, more for small stops."),
 E("C-008", "Expect about three good setups per week", "anecdote_or_demonstration", f"S&D presentation 12:48-13:10; {SRC}", ["frequency"], ["F11-M1"], "Our zone-return test found ~2,000 setups per pair over 7 years, i.e. several per week, with a ~51% hit rate."),
]
claims += [dict(claim_id=f"C-1{i:02d}", version=1, source_type="our_test", statement=s, rung="our_pre_registered_test", provenance=p, tags=t, tested_by=h, our_verdict=v) for i, (s, p, t, h, v) in enumerate([
 ("Window move size is forecastable (quiet / normal / big)", "Families 6 and 7; Phase 3 walk-forward AUC 0.64-0.77 every year", ["size", "forecast", "volatility"], ["H-001"], "Confirmed on a holdout; slightly over-forecasts big days recently (calibration error 3-6 points)."),
 ("Window direction is predictable from time of day, prior windows, key levels, trend or news", "Families 1-4, 8, 9, 10 (A, B, D), 11 (M2-M6)", ["direction"], ["H-005", "H-006", "H-007", "H-008", "H-009", "H-010", "H-011", "H-012", "H-013"], "Not found in ~70 tests; most hit rates sit at 47-51%."),
 ("The 4 PM London fix reverses the prior 15-30 minute move", "Families 10-C and 12", ["fix", "reversal"], ["H-002"], "53-54% overall; passes all Phase 3 gates but is unstable by year and has no after-cost expectancy."),
], start=1)]
for c in claims: print(c["claim_id"], S4.save_claim(c))
H = {h: S2.get_hypothesis(h) for h in ("H-001", "H-002", "H-003")}
rep = {}
E10 = pd.read_csv("results/family10_events.csv"); E11 = pd.read_csv("results/family11_events.csv")
for hid, df in (("H-002", E10[E10.model == "C"]), ("H-003", E11[E11.model == "M1"])):
    g = evaluate_hypothesis(df[["day", "hit"]], n_trials=70, oos_start="2024-01-01", pbo=0.157)
    # mean gross pips: fix reversal 0.56 pip (Family 10 post-hoc); zone-return value not measured in pips -> None
    rep[hid] = skeptical_review(H[hid], g, mean_gross_pips=0.56 if hid == "H-002" else None, round_trip_cost_pips=1.0 if hid == "H-002" else None)
# baseline attribution on the replayed demo prediction
D = ResearchStore("demo_forex_phase2.db"); pr = D.get_prediction("P-DEMO-1")
import sqlite3; o = json.loads(sqlite3.connect("demo_forex_phase2.db").execute("select content_json from outcomes").fetchone()[0])
att = baseline_attribution(pr, o, D.get_hypothesis("H-DEMO")); probs = validate_attribution(att, pr, o)
print("baseline attribution valid:", probs == [], "| noise prob:", round(att["probability_outcome_was_noise"], 2), "| decision:", att["decision_quality"], "| outcome:", att["outcome_quality"])
if not probs: S4.save_attribution(att, "baseline")
# idea queue (all proposed by analysis; none approved)
reg = [(h["hyp_id"], h["status"], h["statement"]) for h in (S2.get_hypothesis(f"H-{i:03d}") for i in range(1, 14))]
eff = lambda amt: {"metric": "hit_rate", "amount": amt, "comparison": "vs 50% null, day-cluster bootstrap"}
ideas = [("I-001", "Reversal after an unusually large 30-minute move at 15:00 New York time", "Phase 2 anatomy: 57.5% in 2020-23 and 57.2% in 2024-26 at the 15:00 hour, the most stable hour; outside the user's windows", eff(0.03)),
         ("I-002", "London fix reversal restricted to pre-fix moves of 6 pips or more", "Development exploration: 55.9% at 6+ pips vs 54.3% at 3+; unconfirmed variant", eff(0.02)),
         ("I-003", "London fix reversal is stronger on days the move-size forecast calls big", "Links the two confirmed findings; untested", eff(0.02)),
         ("I-004", "Supply/demand zone return is stronger when the departure from the zone was faster or larger (3 ATR vs 1.5 ATR)", "Educator claim C-002 (zone strength); our zone test used a single departure size", eff(0.02))]
for i, st, ra, ef in ideas: print(i, S4.submit_idea(i, st, ra, "analysis", ef, reg), S4.queue_state(i))
print("integrity:", S4.verify_integrity() or "ok", "| search burden (queued ideas):", S4.search_burden())
L = ["# Phase 4 report - skeptical review and idea queue", ""]
for hid, r in rep.items():
    L += [f"## {hid} {H[hid]['statement']}", f"Status {r['status']} - stance: **{r['stance']}**", ""]
    L += [f"- [{o['severity'].upper()}] {o['issue']}: {o['why']}  *Would change my mind:* {o['would_change_my_mind']}" for o in r["objections"]] + [""]
L += ["## Cost reality check, fix reversal", "Average gross reversal about 0.56 pip over 30 minutes (Family 10 post-hoc). A 1:1 bracket of 10 pips with a 1.0 pip round-trip cost needs a hit rate of " + f"{cost_check(0.537, 10, 1.0)['break_even_hit_rate']:.1%}" + "; at 53.7% the net edge is " + f"{cost_check(0.537, 10, 1.0)['net_edge_pips_per_trade']:+.2f}" + " pips per trade (the user has set costs aside; this shows how thin the margin is).", "", "## Ideas waiting for your decision (queue)"]
L += [f"- {i}: {st} (source: {ra})" for i, st, ra, ef in ideas]
open("results/phase4_report.md", "w").write("\n".join(L)); print("\n".join(L))
