"""Illustrative only: hypothetical numbers, NOT measured strategy performance."""
from datetime import datetime, timezone
from forex_phase1.core import *
from forex_phase1.sessions import primary_label
from forex_phase1.storage import Phase1Store

now = datetime(2026, 1, 12, 8, 30, tzinfo=timezone.utc)
pair = Instrument("EURUSD", "EUR", "USD", .0001, 5)
# ASSUMPTION ONLY: placeholder retail-style costs; replace with your broker's verified numbers.
costs = CostModel("assumed-retail-v1", "EURUSD", spread_pips=1.0, slippage_pips_per_side=.2,
                  broker="XM (unverified)", effective_from=now, provenance="UNVERIFIED_ASSUMPTION")
for stop in (5, 8, 10, 15, 20):
    print(f"stop {stop:>2} pips -> round-trip cost {cost_in_r(pair, costs, stop)['cost_r']:.2f} R")
print("Session label for", now, "=", primary_label(now))
snap = MarketSnapshot("demo-1", now, now, "EURUSD", primary_label(now), 1.07500, 1.07510, "manual_demo",
                      atr_pips=8.2, volatility_percentile=.61,
                      features={"mid": {"value": 1.07505, "kind": "derived", "formula": "(bid+ask)/2"}})
db = Phase1Store("demo_forex.db")
print(db.save_instrument(pair), db.save_cost_model(costs), db.save_snapshot(snap), "| integrity problems:", db.verify_integrity())
