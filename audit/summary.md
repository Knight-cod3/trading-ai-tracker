# Clock check: live scoring vs Dukascopy re-scoring

Days audited: 6 (2026-12-25 to 2026-12-31). Calls where both feeds produced a hit/miss: 230 of 328.
Same result on both feeds: **97.4%** (official calls only: 98.6%, n=213).
Hit rate (official, both scored): live 50.7% vs Dukascopy 51.2%.

| Rule | Official calls scored on both | Agree | Live hit rate | Dukascopy hit rate |
|---|---|---|---|---|
| A1_london_home_hours | 7 | 100.0% | 57.1% | 57.1% |
| A2_asia_home_hours | 3 | 100.0% | 66.7% | 66.7% |
| B_round_number | 15 | 100.0% | 40.0% | 40.0% |
| D_donchian | 13 | 100.0% | 69.2% | 69.2% |
| F8_trend_pullback_1R | 2 | 100.0% | 50.0% | 50.0% |
| F9_D1_away | 7 | 100.0% | 42.9% | 42.9% |
| F9_H4_away | 6 | 100.0% | 50.0% | 50.0% |
| M1_zone_return | 24 | 100.0% | 66.7% | 66.7% |
| M2_consolidation_fade | 21 | 100.0% | 38.1% | 38.1% |
| M3_follow_through | 16 | 100.0% | 25.0% | 25.0% |
| M4_orb_retest | 10 | 100.0% | 40.0% | 40.0% |
| M5_level_retest | 5 | 100.0% | 20.0% | 20.0% |
| M6_compression_breakout | 24 | 100.0% | 41.7% | 41.7% |
| fix15 | 4 | 100.0% | 50.0% | 50.0% |
| fix_reversal | 9 | 88.9% | 44.4% | 55.6% |
| generic_reversal | 45 | 95.6% | 64.4% | 64.4% |
| reversal_1500 | 2 | 100.0% | 100.0% | 100.0% |

The live record is never changed by this audit. A large, one-sided gap between the two hit rates would mean the live feed's clock offset is flattering or hurting the results.