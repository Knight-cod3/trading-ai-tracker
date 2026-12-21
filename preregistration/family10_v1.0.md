# Family 10 (DRAFT v0.1) - published-evidence models, direction only, zero costs
Not locked; no hit rates seen (only event counts on 2020-2023: A1 1,732 / A2 756 / B 6,428 / C 2,256 / D 3,402 events).
Data: all three pairs, 2020-01-01..2026-12-11, run once. Rules fixed now; nothing tuned. Disclosure: post-2025-06 data was opened once for Family 7.
Measure: hit rate of the called direction (mid prices). Test: one-sided day-cluster bootstrap (10,000) that hit rate > 50%.
Pass = p < 0.01 (5 hypotheses), n >= 300, above 50% in all pairs available (A1: both; B/C/D: >= 2 of 3; A2: USDJPY only), and above 50% in >= 60% of full calendar years 2020-2025.
A1 (Breedon & Ranaldo home-hours drift): London window 02:00-05:00 NY, EURUSD and GBPUSD, call DOWN; outcome sign of window net move, |net| >= 5 pips.
A2: Asian window 20:00-24:00 NY, USDJPY, call UP; same outcome rule. (NY 7-9 and 10-12 windows dropped as ambiguous between European and US hours.)
B (round numbers): levels every 50 pips (xx.xx00/xx.xx50; USDJPY every 0.50). First minute in each window that crosses a level relative to the previous close; call BOUNCE (down if approached from below, up if from above); outcome: side of mid close 30 min later relative to the level, |diff| >= 2 pips. Windows: Asian 20-24, London 2-5, NY 7-9, London close 10-12. Minutes crossing both sides skipped.
C (4 PM London fix): fix = 16:00 London time (11:00 NY, DST-aware). Move = mid(11:00) - mid(10:30); |move| >= 3 pips; call REVERSAL over the next 30 minutes; outcome sign of mid(+30) - mid(fix), |.| >= 1 pip.
D (Donchian trend): at each window start (Asian, London, NY open, London close), if in the last 6 completed H1 bars price closed above the prior 20-bar high (and not below the low), call UP; mirror for DOWN; else no trade. Outcome: sign of window net move, |net| >= 5 pips.
Reporting only: per pair, per window, per year.
Known limits: A1/A2 are fixed-sign rules so they can only pass if there is a persistent drift; year-consistency is required to separate drift from a lucky stretch. Models are one-per-hypothesis; no parameter sweeps.
