# Family 11 (DRAFT v0.1) - six models from the user's own documents, M15, direction only
Not locked; no hit rates seen (only dev event counts, 2020-2023: M1 8,235 / M2 3,462 / M3 5,356 / M4 4,005 / M5 1,074 / M6 3,508).
Data: 3 pairs, 2020-01-01..2026-12-11, run once; nothing tuned. Disclosure: post-2025-06 data opened once before (Family 7).
Common: M15 mid bars; signal at bar close, entry next bar open; entry must be in a user window (NY 20-24, 02-05, 07-09, 10-12), weekday, not within 30 min of Tier-1 events.
Outcome: sign of (mid close 60 min later - entry mid open), |move| >= 3 pips. Test: one-sided day-cluster bootstrap hit rate > 50%.
Pass (each model) = p < 0.0083 (6 models), n >= 300, above 50% in >= 2 of 3 pairs, above 50% in >= 60% of years 2020-2025.
M1 S/D zone first return: demand = bearish base bar then close[+3]-close >= 1.5 ATR(14); zone [low, open] (supply mirrored: bullish base, drop >= 1.5 ATR, zone [open, high]); first later bar entering the zone within 24h, close not beyond the far edge; call bounce.
M2 consolidation fade: 8-bar (2h) efficiency ratio <= 0.3; close in top/bottom 10% of the 8-bar range -> fade; spacing 8 bars.
M3 direction follow-through: 8-bar ER >= 0.6; a bar closing against the trend -> call the trend; spacing 8 bars.
M4 opening-range break with retest: range = first 30 min of each window; close beyond; price returns to the edge; later close back beyond (within 8 bars) -> call the break.
M5 key-level break and retest: levels = prior-day high/low and last confirmed H4 swing high/low, fixed at window start; same break-retest rule as M4.
M6 compression breakout: 8-bar range < 0.6 x mean 8-bar range of the previous 480 bars; first close beyond that range within 8 bars -> call the break.
Reporting only: per pair, per year, per window.
