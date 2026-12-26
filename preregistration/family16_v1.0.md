# Family 16 (DRAFT, awaiting approval): out-of-time replication of the two promising rules on 2003-2019 data
Status: CONFIRMATORY for out-of-time stability. The two rules were found and tuned on 2020-2026 data, and every earlier family has seen all of 2020-2026. The 2003-2019 data below has never been used in any test, so this is genuinely new data. It is not new in time order (it is older), so it cannot tell us whether the rules work NOW. It can tell us whether they were a lasting feature of these markets or a feature of 2020-2026 only.

Data (fixed in advance): Dukascopy 1-minute bid/ask, EURUSD, GBPUSD, USDJPY, every year 2003-2019 (51 files, all validated; EURUSD/GBPUSD/USDJPY 2003 start in May). Mid prices, zero cost, direction only. Times are NY/London local times, handled with historical DST rules.
Rules (frozen, identical to the live shadow rules; code hashes locked):
- R1 London 4 PM fix reversal (H-002 v2): at the London 4 PM fix, move = mid(fix) - mid(fix-30 min); fires if |move| >= 3 pips; call = reversal; outcome = sign(mid(fix+30 min) - mid(fix)); outcomes with |move| < 1 pip are not scored.
- R2 15:00 NY reversal (H-014): move = mid(15:00) - mid(14:30); fires if |move| >= 1.5 x mean |same move| of the previous 40 weekdays (at least 20 needed); call = reversal; outcome = sign(mid(15:30) - mid(15:00)); zero moves not scored.
Test: hit rate vs 50%, one-sided, day-cluster bootstrap (10,000 resamples of days), pooled over the three pairs and all years. Two primary tests, so alpha = 0.05/2 = 0.025 each.
Pass (each rule separately): n >= 500 scored events, p < 0.025, above 50% in at least 2 of 3 pairs, and above 50% in at least 60% of the 16 full calendar years 2004-2019.
Sample-size note: the live-tracking estimates were roughly 1.5 fix events and 0.4 reversal events per day across the three pairs, so I expect thousands of R1 events and about a thousand or more R2 events. If a rule has fewer than 500 events, it is reported as "inconclusive, too few events", not as a fail.

Descriptive results, reported but NOT part of pass/fail: hit rate by pair, by year, by era (2003-07, 2008-13, 2014-19); mean gross pips per event; the same rule on 2020-2026 for comparison (already seen); a time-trend check (does the hit rate fade with year?); and a placebo for each rule at shifted clock times (R1 at London 14:00 and 18:00, R2 at 13:00 and 16:00 NY) to see whether any effect is specific to the fix/15:00 or is a generic 30-minute reversal.

What each outcome means (declared now):
- Passes: the rule was a lasting feature across 17 years. It stays "promising" in the live tracker. It does not prove an after-cost edge (the earlier gross edge was about half a pip) and does not predict that it still works.
- Fails with n >= 500: the rule is an artifact of 2020-2026 selection. I would propose moving it to "unstable/control" in the live tracker (claimed rate 50%). You decide; only you can change a rule's tier.
- Mixed or inconclusive: reported as such, no tier change.
Limits: markets in 2003-2007 differ (wider spreads, no modern algorithmic fix flows); a failure there is less decisive than a failure live. Dukascopy's early bid/ask spread looks synthetic (a flat 1.30 pips in EURUSD 2003-06), which does not affect mid-price direction. All thresholds (3 pips, 1.5x, 500 events, 60% of years) are fixed here and not tuned.
Rules of the process: lock with SHA-256 + code hashes, run once, report every result including failures, no re-runs, no looking at outcomes before the lock.
