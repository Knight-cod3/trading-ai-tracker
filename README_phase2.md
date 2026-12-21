# Phase 2 - research memory (hypothesis registry, prediction ledger, outcome records, shadow book)
Package: forex_phase2/ (uses Phase 1's append-only, hash-chained storage design). Same limits as Phase 1: tamper-EVIDENT, not tamper-proof; record head_hash(table) outside the file.
## Rules the code enforces (refuses otherwise)
- Hypotheses: versioned; rule changes need a pre-registered prediction and expected improvement; VALIDATED must be earned (n>=30, OOS n>=30, expectancy CI above 0, pre-registration ids); RETIRED is final; discretionary/hybrid need a written rationale.
- Predictions: written before the outcome, immutable; need horizon, probability in [0,1], a machine-checkable win/lose/ambiguous definition, and falsifiers; shadow entries need a reason; hypotheses with sample_n<30 or no out-of-sample data may only be logged as shadow (INSUFFICIENT EVIDENCE); RETIRED hypotheses cannot predict; future timestamps refused.
- Outcomes: only after the horizon ends; classified mechanically (confirmation / falsification / ambiguous; same-minute double touch counts as falsification); one per prediction; coverage flag for data gaps.
- Calibration: stated probability vs realised confirmation rate, Brier score, acted-on vs shadow counts (read-only).
## Use
python3 scripts/seed_registry_from_ledger.py forex_phase2.db   # loads the 13 hypotheses we have tested (2 PROVISIONAL, 2 REGIME_UNSTABLE, 9 RETIRED)
python3 scripts/demo_pipeline_fix_example.py                   # one replayed prediction -> outcome (demo, not evidence)
Tests: python3 -m pytest tests/test_phase2.py
## Not built yet (Phase 3+)
Walk-forward and multiple-testing machinery inside the system, the LLM attribution layer, live feeds, notifications, dashboard.
