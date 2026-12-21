# Family 9 v1.0 LOCKED - key levels, Asian window, validation data
Origin: development scan (2020-2023, 608 combinations) showed a faint pattern, not significant after multiple-comparison correction: in the Asian window (NY 20:00-24:00) price moves AWAY from the nearest key level (53.6% for yesterday's high/low, 54.5% for last confirmed H4 swing high/low). User approved confirmation 2026-12-19.
Data: validation 2024-01-01..2025-06-30 (never used for this idea). Pairs EURUSD, GBPUSD, USDJPY pooled.
Setup per day/pair: price = mid open at 20:00 NY. Levels use completed bars only. Level pair H (last swing/prior-day high) and L; require one above and one below price. Prediction: direction away from the nearer level (nearer above -> down; nearer below -> up). Outcome: sign of net move (mid close at 23:59 minus open); windows with |net|<5 pips excluded.
H1: yesterday's high/low (D1, 17:00 NY roll). H2: last confirmed H4 swing high/low (3-bar fractal, confirmed one bar later).
Test: hit rate > 50%, one-sided, day-cluster bootstrap (10,000, days resampled across pairs). Each hypothesis passes if p < 0.025 (Bonferroni, 2 tests), n >= 300, AND hit rate > 50% in >= 2 of 3 pairs.
Reported only: by year, by distance quartile. No tuning. Costs ignored (direction only).
