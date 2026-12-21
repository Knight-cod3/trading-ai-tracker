# Family 7 pre-registration v1.0 - ONE-SHOT HOLDOUT CONFIRMATION of the frozen move-size forecast (LOCKED 2026-12-17, user approved opening the holdout once)
Frozen artifact: models/forecast_v1.pkl (sha256 recorded in the lock). Trained on data <= 2025-06-30 only; tier thresholds and odds table come from expanding walk-forward out-of-sample predictions (test years 2022-2025H1).
Holdout data: New York dates 2025-07-01 through the end of the supplied files (11 Dec 2026), never loaded before. Pairs pooled: EURUSD, GBPUSD, USDJPY. Windows: A2L 03-08, LONDON 02-05, NY 07-09, LCLOSE 10-12.
Tests (same definitions and gates as Family 6, no changes):
 T1 (4 tests): AUC of predicted probability vs (range/scale > frozen median), day-cluster bootstrap (B=2000, seed 20261222). Pass: AUC >= 0.58 and one-sided p(AUC>0.5) < 0.05/4 = 0.0125.
 T2 (4 tests): P(|net move| >= 20 pips) in the "big" tier minus the "quiet" tier (frozen thresholds), day-cluster bootstrap (B=2000, seed 20261223). Pass: difference > 0 and one-sided p < 0.0125.
Reporting only: by-pair, by-tier odds vs the frozen odds table (P_up20, P_down20, P_inside20), counts, mean absolute calibration error.
Direction is NOT tested (failed in Families 1-6; the model makes no direction claim).
One-shot rule: the runner creates a marker file before loading holdout data and refuses to run if it exists. No re-tuning after seeing results. A failed test means the forecast is not confirmed and is not re-run.
