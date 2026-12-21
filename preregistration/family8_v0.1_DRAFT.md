# Family 8 (DRAFT v0.1) - user's trend-pullback strategy, scaled to window-size trades
Status: DRAFT, not locked, no outcomes seen. Only candidate COUNTS on development (EURUSD 150, GBPUSD 153, USDJPY 173 after time/news filters).

## Rules (user's concept, one timeframe step down; relaxed trigger reading chosen by user)
- Frames: bias = H4, impulse leg = H1, trigger = M15 (original: D1 / H4 / H1). H4/D buckets anchored 17:00 NY.
- Bias: H4 close vs 100-bar average AND last two confirmed H4 swing lows rising (highs falling for shorts). 3-bar swings, confirmed one bar later.
- Leg: H1 move between consecutive confirmed swings >= 2.0 x ATR(14, simple mean, H1).
- Pullback: extreme retraces 50-79% of leg; >79% (or full) kills the leg. One trade per leg.
- Trigger (relaxed): M15 close beyond the last minor M15 swing formed since the leg end, bias direction, pullback extreme inside zone; trigger-bar close need not be inside zone. Lookahead 24h.
- Entry: market at next M15 open (bid/ask). Costs: +0.7 pip markup, 0.2 pip slippage each side (gross also reported).
- Stop: pullback extreme -/+ 0.25 x ATR(H1). Skip if risk > 2.5 x ATR(H1). Target 2R. Ambiguous minute = loss. Max hold 8 hours, then exit at market.
- Entry windows (NY): 20-24, 02-05, 07-09, 10-12; weekdays; none within 30 min of Tier-1 events.
- Pairs: EURUSD, GBPUSD, USDJPY. Data 2020-01 .. 2026-12-11, run ONCE (no tuning; rules fixed by user's doc).
  Disclosure: 2025-07+ was opened for Family 7 (forecast model); nothing here is tuned on it.

## Primary test
Pooled net mean R > 0, day-cluster bootstrap one-sided p < 0.05, AND beats the random-entry baseline (same stop/target/hold rules, same windows, random direction-matched-count entries, 1,000 draws; observed above 95th pct). Needs >= 300 trades pooled, else "underpowered", not pass/fail.
## Reporting only (no pass/fail): gross R; per pair; per window; per year; strict in-zone trigger; variants (50/200 MA, leg 1.5/3, zone 62-79, FVG, 1.5R/3R); original swing version D1/H4/H1; trades on forecast-"big" days (frozen model) vs quiet.
## Kill criteria: net mean R <= 0, or fails baseline, or positive in < 2 of 3 pairs => not usable.
