# Phase 6 - validation (machinery; the evidence itself takes months of live data)
Roadmap (spec): extended shadow testing, then observation-only live for at least 3 months, first live candidate no earlier than month 7. Nothing here trades, and nothing can be promoted today: there is no live record yet.
## What it does
- Stage ledger (forex_phase6/stages.py): SHADOW -> OBSERVATION_LIVE -> CANDIDATE, or RETIRED (final). Only a human can move a rule, with a written rationale and a gate report that passes every gate; 90 days minimum in each stage; one step at a time; paper and live books are never pooled.
- Gates (gates.py, thresholds declared in advance): 90+ days and 300+ scored events; predictions logged before outcomes; stated probability honest (claimed rate inside the live 95% range and observed not more than 3 points below); beats 50% on its own (cluster bootstrap p<0.05); beats 50% after accounting for ALL tracked rules (White-style reality check, realitycheck.py); above 50% in at least 60% of calendar quarters; profitable after executable spreads (95% lower bound above 0); no drift alarm.
- Kill switch (killswitch.py): halts new predictions on a stale feed (DATA_DEGRADED), on a drawdown limit if you set one, or by hand (create a file named HALT). Only a human can resume, with a reason. Earlier predictions are still scored while halted.
- Alerts (alerts.py, spec L10): refuses to produce an alert without evidence, probability, invalidation level and caveat; always says "observation only, not a trade recommendation" and states the live record and sample size.
- Overrides log (overrides.py): PASS/WATCH/TAKE decisions with a mandatory rationale, hash-chained.
- Nightly review (review.py) and validation report: scripts/phase6_report.py writes phase6_validation_report.md and phase6_nightly_review.md.
## Use
python3 scripts/phase5_tick.py --data "..."      # every few minutes (now also runs the kill switch and prints alerts)
python3 scripts/phase6_report.py                 # nightly
## Limits
- Spec step 4 asks for White's Reality Check; this is a day-resampled version over the tracked rules, not a full replication of White's or Hansen's variants.
- The 90-day clock for each rule starts when the stage ledger first registers it (first run of phase6_report.py), so run it when live tracking actually starts.
- Tamper-evident, not tamper-proof: record the chain head hashes somewhere outside these files.
- A rule passing every gate would still only be "eligible for human review". Whether to ever act is yours; sizing and risk are yours; no capital you cannot lose entirely.
Tests: python3 -m pytest tests/test_phase6.py
