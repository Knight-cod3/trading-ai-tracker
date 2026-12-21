# Family 5 pre-registration - DRAFT v0.1 (NOT LOCKED; awaiting user approval)
Origin: development-data (2020-2023) breakdown of the confirmed 60-min-extreme fade (Family 4 H_a). Break size and volatility were the only conditions that helped in all three pairs. Because these conditions were chosen after looking at development data, confirmation uses VALIDATION 2024-01-01..2025-06-30 (already used for Families 3 and 4: treat its evidence as weaker each time) and then, only with user approval, the sealed holdout once.
Rule (per pair, 1-min mid prices): an event is a 1-min close beyond the previous 60-minute high or low (events >= 10 min apart). Direction = fade (back toward the broken level). Exit = 60 minutes after the event close (time exit; no target/stop, because on development data a timed exit beat every TP/SL pair tested). Measure = gross pips gained.
R1: break distance >= 1.5 pips beyond the extreme.
R3: R1 AND previous-60-min range >= the 2/3 quantile of the DEVELOPMENT sample for that pair.
Tests: 2 rules x 3 pairs = 6. One-sided day-cluster bootstrap, B=10000, seed 20261219, alpha = 0.05/6 = 0.00833, n >= 200.
Reporting only (cannot change pass/fail): net of the pair's median feed spread; results by year; events per day; overlap of simultaneous positions.
Development reference (not evidence): EURUSD R3 +0.76 pips @60 (n=4,806); GBPUSD +0.55; USDJPY +0.39.
Caveats stated in advance: conditions were selected on development data; data feed not independently verified; per-event means, not a portfolio simulation (positions can overlap).
