# Family 3 pre-registration — DRAFT v0.1 (NOT LOCKED; awaiting user approval)

## Origin (honest provenance)
Hypotheses come from a descriptive look at DEVELOPMENT data (2020-2023) after the user's observation about window behaviour. That data is now "used for design" and cannot confirm anything. Confirmation uses VALIDATION (2024-01-01..2025-06-30), which has never been loaded. Holdout stays sealed.

## What the exploration found (development, descriptive)
- Window sizes (mean 1-min mid range, pips): EURUSD Asian 20-00: 21.7 (median 18.8); London 02-05: 35; NY 07-09: 32; London close 10-12: 34; Asian-to-London 03-08: 43. GBPUSD about 1.4x EURUSD. USDJPY 36-43.
- "Rises then returns toward the open": mean |close-open| / mean range = 0.47-0.52 in every window. That is the value a driftless random walk gives (0.50). Round trips track range size, not session. No evidence of special reversion.
- Continuation (first-half direction predicts second half): correlation about 0 for EURUSD and GBPUSD in every window. Only USDJPY shows positives (NY +0.09, London close +0.12, mid-morning +0.12).
- Cost-aware trade version (enter at midpoint in first-half direction, exit at window end, no TP/stop): only USDJPY NY 07-09 positive: +2.1 gross pips (se 1.0), about +0.8 after assumed ~1.3 pips cost. One cell of 15-20 looked at; at ~2 sigma that is within what chance produces.

## Confirmatory hypotheses (3, all USDJPY)
Trade rule: at window midpoint M enter in the direction of the mid move from window start to M if |move| >= 3 pips; exit at the last minute of the window; protective stop 40 pips (gap rule as in simulator); no target. Costs: scenario B (0.7 pip markup + feed bid/ask) and 0.2 slippage on entry and stop exits (timeout exit slippage as in simulator).
- F3a: NY 07:00-09:00, enter 08:00, exit 08:59
- F3b: Mid-morning 09:00-10:00, enter 09:30, exit 09:59
- F3c: London 02:00-05:00, enter 03:30, exit 04:59
Metric: mean net pips per trade, one-sided test mean > 0, stationary bootstrap (mean block 5, B=10000, seed 20261217).
Pass (validation): n >= 150, mean net pips > 0, one-sided p < 0.05/3 = 0.0167. Reporting only: same rules on EURUSD and GBPUSD (expected null; serve as negative controls), news-days vs non-news days.
Anything passing goes to the sealed holdout once, with the same test, and only after your explicit approval.

## Explicitly NOT tested (and why)
- "Hold a 15-20 pip move for the whole window": needs a direction rule first; before a direction exists, long and short each lose about the cost. Families 1-2 already tested fixed-direction trades from window starts.
- Eyeballed chart patterns from recent charts (e.g. Dec 2026 GBPUSD): those dates sit in the sealed holdout and must not guide design.

## Expectation
Low odds. One lone development cell at ~2 sigma is a normal outcome of looking at ~18 cells. A pass on validation would be encouraging, not proof.
