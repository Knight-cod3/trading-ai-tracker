# Phase 3 - statistical intelligence (forex_phase3/)
- multitest: Bonferroni, Holm, Benjamini-Hochberg, expected best-of-N noise z (what the best of N useless tests looks like).
- bootstrap: one-sided day-cluster bootstrap p-value (events on one day are not independent).
- calibration: reliability table, ECE, Brier decomposition (reliability / resolution / uncertainty), isotonic or Platt recalibration fitted on TRAINING predictions only, refuses < 300 predictions.
- walkforward: expanding or rolling splits by year/quarter with an embargo (purge) before each test period; asserts no train/test overlap.
- pbo: probability of backtest overfitting (combinatorially symmetric cross-validation).
- gauntlet.evaluate_hypothesis: gates = enough events, OOS present, multiple-testing-adjusted p, holds OOS, year consistency, beats best-of-N noise, PBO. Output = PASS / FAIL / INSUFFICIENT plus a RECOMMENDED registry status. VALIDATED is only recommended when an after-cost expectancy CI above zero is supplied; direction-only evidence caps at PROVISIONAL.
Tests: python3 -m pytest tests/test_phase3.py. Applied to our results: python3 scripts/phase3_apply_to_our_results.py
Limits: the gauntlet judges what you give it. If the search burden (n_trials) is understated, or the 'out-of-sample' period was seen during discovery, the verdict is too kind; both are stated in each report.
