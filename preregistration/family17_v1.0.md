# Family 17 v1.0 - generic 30-minute reversal after large moves (APPROVED by user 2026-12-26)
Rule at every NY hour mark (24/day, weekdays, market open): move over prior 30 min (mid open[i]-open[i-30]); fire if |move| >= 1.5 x mean |same move| at same NY hour over prior 40 weekdays (>=20 valid needed); call reversal; outcome sign(mid open[i+30]-open[i]) (zero moves excluded).
Pairs: EURUSD, GBPUSD, USDJPY. alpha 0.025 each, one-sided day-cluster bootstrap vs 50%.
T1 (2003-2019, mid): PASS if hit>50% (p<alpha) and >=2 of 3 pairs above 50%.
T2 (2020-2026-12-11, real bid/ask; buy at ask / sell at bid at entry, opposite side at exit): PASS only if hit>50% (p<alpha) AND mean net pips > 0.
Descriptive only: by hour, pair, year, move-size bucket (1.5-2x, 2-3x, 3x+).
Caveats: 2003-2019 used by Family 16 for the 4PM fix and 15:00 hours; 2020-2026 seen by earlier families. Live data after 2026-12-11 is the final judge.
