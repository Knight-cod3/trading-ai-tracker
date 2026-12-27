# Family 19 v1.0 - time-of-day sweep of the window strategies (APPROVED by user 2026-12-27)
Strategies (all frozen definitions from earlier families, direction only, outcome = sign of net move over the window):
S1 Donchian trend state at window start (H1) -> call continuation (F10-D).
S2 Move away from nearest prior-day high/low at window start (F9-D1).
S3 Prior 4-hour bias (H4 close vs open, last complete bar) -> call continuation.
Start hours: every NY hour 0..23 (market open), window 120 min, outcome min |net| 5 pips. Pairs pooled (EURUSD, GBPUSD, USDJPY).
Cells: 3 strategies x 24 hours = 72. T1 discovery 2003-2019: one-sided day-cluster bootstrap, Bonferroni alpha = 0.05/72. Only cells passing T1 go to T2.
T2 confirmation 2020-2026-12-11 on the passed cells only: hit > 50%, p < 0.05 / (number passed), >= 2 of 3 pairs above 50%.
Descriptive: reach of 5/10/25/50 pips in the called direction; by pair/year/era.
Expectation stated in advance: S1 and S2 failed in their original windows; most cells will not pass. A pass in T1 for a cell also in your four windows is a replication; outside them it is a new lead needing the live tracker.
Implementation notes: window 120 min from NY hour start; outcome = mid close at window end minus mid open at start; |net|>=5 pips; higher-timeframe bars used only once complete; goal tiers 5/10/25/50 pips.
