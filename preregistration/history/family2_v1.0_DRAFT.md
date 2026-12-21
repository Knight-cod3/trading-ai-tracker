# Family 2 pre-registration — DRAFT v1.0 (NOT LOCKED; awaiting user approval)

## Purpose
Test 12 generic, rule-based conditional hypotheses tied to the user's session windows. These are templates, not the user's own entry rules (Family 3).

## Data / splits (same as Family 1)
EURUSD, GBPUSD, USDJPY, 1-min bid/ask. Development <= 2023-12-31 (used now). Validation 2024-01-01..2025-06-30 and holdout after (sealed, opened only after development survivors are fixed).

## Hypotheses (12), NY clock
Drift (O = mid at start, t0 = decision time; sign of mid return O->t0 gives direction; C = continue, R = reverse):
- D_LON_C/R: O 02:00 -> t0 03:00
- D_NY_C/R: O 07:00 -> t0 08:00
- D_LC_C/R: O 03:00 -> t0 10:00
Range break (range of O window; first 1-min mid CLOSE beyond it, entry next bar; B = with break, F = fade; ranges < 5 pips skipped; window max in minutes):
- B_LON_B/F: range 02:00-03:00, watch 60 min
- B_NY_B/F: range 07:00-08:00, watch 60 min
- B_ASL_B/F: range prior-evening 19:00 -> 03:00, watch 120 min
Min O coverage 50% of minutes. One trade per hypothesis per day.

## Grid per hypothesis x pair
Targets {5,10,15} x stops {5,10,15} x horizons {60,120} = 18 -> 12 x 3 x 18 = 648 cells. Direction is set by the hypothesis (no long/short split).
Cumulative project trials: 864 + 648 = 1,512 (reported).

## Costs / simulation
Identical to Family 1 v1.2 simulator. Primary cost scenario B (0.7 pip markup, 0.2 slip). A and C reporting-only. Ambiguous bar = loss.

## News filter
Calendar: US NFP, US CPI, FOMC, ECB, BoE, BoJ (calendar/events_tier1_utc.csv, sha256 of the minute array recorded in the lock). UK CPI EXCLUDED: only 40 of ~84 dates could be sourced; none are filled from memory. Nominal times are assumed (not sourced); each event is widened by +/-60 min (+/-180 for BoJ, which has no fixed minute).
PRIMARY: trades whose window [O_start, t0 + watch + 120 min] contains a buffered event are EXCLUDED. "News only" and "all days" are reporting-only.

## Survival (development)
n >= 300 (after news exclusion); mean net R > 0; family-adjusted p < 0.05 (studentised max-t stationary bootstrap, B=10000, mean block 5, seed 20261214, over all 648 cells); AND above the 90th percentile of a direction-shuffle placebo (same entry times, direction randomised, 200 draws per cell).
Validation: Bonferroni one-sided p < 0.10 across survivors. Holdout: once.

## Expectations (honest)
Family 1 showed costs dominate at these stops. Prior probability of any survivor is low; expected false-alarm rate at p<0.05 is ~6% per the synthetic calibration, so a lone marginal survivor should be treated as noise until validation.

## Needs to be built before locking
Direction-shuffle placebo runner; Family 2 run script; lock file with hashes of cond.py, the event array and data manifest.
