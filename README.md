# Forex Research Assistant (v0.3): Phase 1 foundation + Step 2 study engine

Advisory research tooling only. No trade execution, no broker connection, no signals, no LLM.

## Layout
* `forex_phase1/`  instruments, cost model (cost in R), expectancy, validated snapshots, DST-aware calendar, tamper-evident SQLite store
* `forex_study/`   event-study engine: stage-gated loader, trade simulator, panel builder, family-wise bootstrap, synthetic data
* `preregistration/family1_v1.2_LOCKED.json` + `.sha256` + `data_manifest.txt` (file hashes) + `history/`
* `tests/` 90 tests incl. an independent bar-by-bar reference simulator; `scripts/` calendar check and synthetic calibration

## Run
```
pip install -e ".[dev]" && pytest -q
python scripts/synthetic_calibration.py 40      # synthetic only
(cd preregistration && sha256sum -c family1_v1.2_LOCKED.sha256)
```

## Status of claims (read before trusting anything)
* Verified by tests: arithmetic, DST/calendar rules, append-only/tamper-evidence behaviour, simulator vs independent reference.
* Verified against the real files: UTC timestamps (bar = start of minute), calendar vs 7.76M bars (0 outside the market-open rule).
* NOT verified: broker costs (XM numbers are assumptions), the 2026 data (after the analyst's knowledge cutoff), holiday behaviour.
* The store is tamper-EVIDENT, not tamper-proof: someone with file access can rebuild tables; verify_integrity() and a recorded head_hash detect it.
* Synthetic results (calibration/power) test the machinery only and say nothing about real markets.
* Fills happen at trigger levels plus slippage; see the pre-registration for the stated assumptions.
* DEFAULT_WINDOWS are New York clock times, not exchange-local clocks (see sessions.py docstring).
* Swap fields use the broker/MT5 sign convention (positive = you receive).
