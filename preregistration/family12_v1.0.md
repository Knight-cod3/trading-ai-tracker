# Family 12 v1.0 LOCKED - 4 PM London fix reversal variants (confirmation)
Origin: development exploration 2020-2023 on Family 10 model C: shorter lookback and horizon looked stronger (15m/15m 57.6%, 15m/30m 56.3%). User approved 2026-12-19.
Data: 2024-01-01..2026-12-11, three pairs. Disclosure: Family 10 model C already covered this period (30m/30m), so this confirmation is only partly independent.
Fix = 16:00 London time (DST-aware). V1: move = mid(fix) - mid(fix-15m), |move| >= 3 pips, call reversal; outcome sign of mid(fix+15m) - mid(fix), |.| >= 1 pip. V2: same move, outcome at fix+30m.
Test: one-sided day-cluster bootstrap hit rate > 50%. Pass each variant: p < 0.025 (2 variants), n >= 300, above 50% in >= 2 of 3 pairs, above 50% in >= 2 of the 3 calendar years (2024, 2025, 2026).
Run once; nothing tuned. Reporting only: per pair, per year.
