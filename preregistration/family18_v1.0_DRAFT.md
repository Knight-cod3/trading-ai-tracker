# Family 18 v1.0 DRAFT - does a large move just before a window predict the window's direction? (NOT approved, NOT locked)
Windows (NY): ASIA 20:00 (240 min), LONDON 02:00 (180), NY 07:00 (120), LCLOSE 10:00 (120).
Signal at window start i: pre-move = mid open[i]-open[i-30]; fire if |pre-move| >= 1.5 x mean |same move| at this window start over prior 40 weekdays (>=20 needed). Call = reversal of the pre-move.
Outcome: sign(mid close at window end - mid open at window start) (|net| >= 5 pips, as the tracker's window rules; smaller excluded).
T1 2003-2019, pooled windows and pairs; T2 2020-2026-12-11. Both must pass: hit > 50% (one-sided day-cluster bootstrap, alpha 0.025 each) and >= 2/3 pairs above 50%.
Descriptive: by window, pair, year, pre-move size bucket, and mean gross window move in the called direction (pips) vs 25-50 pip target reach rate (share of events where the window moved >= 25 pips in the called direction).
Costs: not part of pass/fail (user's stated aim is direction); spread-adjusted mean reported for reference.
