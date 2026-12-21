# Family 14 (DRAFT, awaiting approval): two follow-up looks at Family 13 leads
Status: EXPLORATORY. Both leads were found on data we have already used, and no untouched data exists, so nothing here can be confirmed. A "pass" would mean "still there on a different slice", not "proven".
alpha 0.025 each (Bonferroni over 2). Day-cluster bootstrap 10,000. Zero-cost direction unless stated.

T1 (H3 follow-up) Fix reversal (>=3 pips, 30m/30m) on forecast-big vs other days, using 2020-01-01..2021-12-31, the years F13 did not use. Forecast = walk-forward model; for 2020-21 there is no earlier training data, so use the frozen model's features with a model trained on 2022-2023 only (out-of-time, backwards). Pre-registered direction: other-day hit rate > big-day hit rate (the F13 pattern). Pass: both groups n>=200, difference >0 with one-sided p<0.025, same sign in >=2 of 3 pairs.
 Limit: big-day vs other-day split is again from the same forecast family; backward model is weaker than forward.

T2 (H1 USDJPY) 15:00 NY reversal (>=1.5x typical 30-min move), USDJPY only, executable bid/ask, 30-min hold, zero markup, plus a 1-pip all-in cost sensitivity. Pass: n>=300, mean net pip per trade >0 with one-sided p<0.025, positive net in >=5 of 7 years, and still positive with the 1-minute entry gap.
 Limit: USDJPY was picked because it was the best pair in F13, so selection bias is built in; 2020-2026 is the same data.

Rules: lock with SHA-256 + code hashes, run once, report all results, no re-runs.
Live follow-up (separate): shadow-track H1 and fix reversal in the Phase 2 ledger once Phase 5 feeds exist; that is the only real out-of-sample test.
