"""Seed the Phase 2 hypothesis registry (forex_phase2.db) from everything tested so far. Usage: python3 seed_registry_from_ledger.py [db_path]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from forex_phase2 import ResearchStore
db = sys.argv[1] if len(sys.argv) > 1 else "forex_phase2.db"; S = ResearchStore(db)
def H(i, stmt, status, n, oos, measure, result, prereg, cond=None, note=""):
    return dict(hyp_id=f"H-{i:03d}", version=1, type="systematic", statement=stmt, conditions=cond or {}, target_rule="see pre-registration", invalidation_rule="see pre-registration",
                status=status, evidence=dict(sample_n=n, out_of_sample_n=oos, measure=measure, result=result, expectancy_after_costs={"value": None, "ci_95": None}, note=note or "Direction-only, zero-cost measures; no after-cost expectancy has been established."),
                modification_log=[], preregistration_ids=prereg)
R = [
 H(1, "Window move SIZE is forecastable from prior-volatility and calendar features (quiet / normal / big tier)", "PROVISIONAL", 10000, 3000, "AUC and tier gap", "AUC 0.67-0.79 on validation and holdout; tier gap passed 3 of 4 windows; recent big-move rate lower than long-run", ["F6", "F7"], note="Forecasts size only, never direction."),
 H(2, "London 4 PM fix: reverse the prior 30-minute move (>=3 pips) over the next 30 minutes", "PROVISIONAL", 3852, 1356, "hit rate", "53.7% (p<0.0001); 15m/15m variant 53.2% on 2024-26 but 2025 only 45.9%", ["F10-C", "F12"], {"move_min_pips": 3, "lookback_min": 30, "horizon_min": 30}),
 H(3, "Supply/demand zone first return bounces (M15 base candle + 1.5 ATR departure)", "REGIME_UNSTABLE", 13969, 0, "hit rate", "51.4% overall; 52-53% in 2020-23, ~50% in 2024-25", ["F11-M1"]),
 H(4, "Reversal after a close beyond the 60-minute extreme (30 min)", "REGIME_UNSTABLE", 16000, 0, "gross pips", "+0.26 EURUSD / +0.38 USDJPY pips, below spread; conditioned version failed", ["F4", "F5"]),
 H(5, "Time-of-day entries and conditional drifts earn after costs", "RETIRED", 1512, 0, "net R", "0 of 1,512 cells survived; median -0.16R", ["F1", "F2"]),
 H(6, "USDJPY window continuation", "RETIRED", 1500, 0, "pips", "0 of 3 passed", ["F3"]),
 H(7, "Direction after the opening stretch of the window (big-move days)", "RETIRED", 2000, 0, "hit rate", "no pass in any window; 138 big-day rules max |z|=2.3", ["F6"]),
 H(8, "Trend-pullback strategy (H4/H1/M15, 50-79% zone) calls direction", "RETIRED", 774, 0, "win rate vs random direction", "25.2% at 2R vs 27.2% random; 48.6% at 1R", ["F8"]),
 H(9, "Key levels: price moves away from the nearest level in the Asian window", "RETIRED", 1312, 0, "hit rate", "52.6% / 53.2% (p 0.30 / 0.15)", ["F9"]),
 H(10, "Home-hours drift (EUR/GBP down in London hours, USDJPY up in Asia)", "RETIRED", 4321, 0, "hit rate", "49.0% / 50.7%", ["F10-A"]),
 H(11, "Round-number bounce (50-pip levels)", "RETIRED", 10823, 0, "hit rate", "48.3%", ["F10-B"]),
 H(12, "Donchian trend breakout sets the window direction", "RETIRED", 6711, 0, "hit rate", "49.8%", ["F10-D"]),
 H(13, "Consolidation fade, direction follow-through, opening-range break, level retest, compression breakout", "RETIRED", 30000, 0, "hit rate", "50.3 / 50.8 / 49.3 / 47.6 / 47.3 percent; none passed", ["F11-M2..M6"]),
]
for h in R: print(h["hyp_id"], h["status"], S.save_hypothesis(h))
print("integrity:", S.verify_integrity() or "ok"); print("head hash (record this outside the file):", S.head_hash("hypotheses"))
