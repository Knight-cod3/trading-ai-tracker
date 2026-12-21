# Phase 4 report - skeptical review and idea queue

## H-002 London 4 PM fix: reverse the prior 30-minute move (>=3 pips) over the next 30 minutes
Status PROVISIONAL - stance: **do not rely on this**

- [HIGH] No after-cost expectancy: Only direction (hit rate at zero cost) was measured; a hit rate above 50% can still lose money after spread and slippage.  *Would change my mind:* A measured after-cost expectancy with a confidence interval above zero, on unseen data.
- [HIGH] Average gross move is below the round-trip cost: Mean gross edge 0.56 pips vs cost 1.00 pips: negative after costs.  *Would change my mind:* A larger average edge per trade (bigger moves, better entry) or lower costs.
- [MEDIUM] Chosen from many tests: The idea was one of about 70 tried; the best of that many useless ideas still looks significant.  *Would change my mind:* A pass on data that did not exist when it was chosen (live shadow results).
- [HIGH] Effect is fading: First two years 0.579 vs last two years 0.540.  *Would change my mind:* Recent-period results back near the early level, or a reason the effect is regime-bound.
- [MEDIUM] Small edge: Hit rate 0.537 is within 5 points of a coin flip; small mis-measurements or costs erase it.  *Would change my mind:* A larger or more stable edge.
- [MEDIUM] Discovery and confirmation overlap: The out-of-sample period may have been seen during discovery or variant selection; it is only as independent as the process was.  *Would change my mind:* Forward results logged in the shadow book before outcomes are known.

## H-003 Supply/demand zone first return bounces (M15 base candle + 1.5 ATR departure)
Status REGIME_UNSTABLE - stance: **watch only; treat as unproven**

- [HIGH] No after-cost expectancy: Only direction (hit rate at zero cost) was measured; a hit rate above 50% can still lose money after spread and slippage.  *Would change my mind:* A measured after-cost expectancy with a confidence interval above zero, on unseen data.
- [MEDIUM] Chosen from many tests: The idea was one of about 70 tried; the best of that many useless ideas still looks significant.  *Would change my mind:* A pass on data that did not exist when it was chosen (live shadow results).
- [MEDIUM] Small edge: Hit rate 0.514 is within 5 points of a coin flip; small mis-measurements or costs erase it.  *Would change my mind:* A larger or more stable edge.
- [MEDIUM] Not positive every year: 71% of years above the null.  *Would change my mind:* Positive in all or nearly all new years.
- [MEDIUM] Discovery and confirmation overlap: The out-of-sample period may have been seen during discovery or variant selection; it is only as independent as the process was.  *Would change my mind:* Forward results logged in the shadow book before outcomes are known.

## Cost reality check, fix reversal
Average gross reversal about 0.56 pip over 30 minutes (Family 10 post-hoc). A 1:1 bracket of 10 pips with a 1.0 pip round-trip cost needs a hit rate of 55.0%; at 53.7% the net edge is -0.26 pips per trade (the user has set costs aside; this shows how thin the margin is).

## Ideas waiting for your decision (queue)
- I-001: Reversal after an unusually large 30-minute move at 15:00 New York time (source: Phase 2 anatomy: 57.5% in 2020-23 and 57.2% in 2024-26 at the 15:00 hour, the most stable hour; outside the user's windows)
- I-002: London fix reversal restricted to pre-fix moves of 6 pips or more (source: Development exploration: 55.9% at 6+ pips vs 54.3% at 3+; unconfirmed variant)
- I-003: London fix reversal is stronger on days the move-size forecast calls big (source: Links the two confirmed findings; untested)
- I-004: Supply/demand zone return is stronger when the departure from the zone was faster or larger (3 ATR vs 1.5 ATR) (source: Educator claim C-002 (zone strength); our zone test used a single departure size)