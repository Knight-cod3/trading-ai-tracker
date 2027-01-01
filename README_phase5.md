# Phase 5 - live shadow tracking (advisory only, never trades)
What it does: every few minutes it reads the newest 1-minute files, writes any signal from the two rules we are tracking into the Phase 2 prediction ledger BEFORE the outcome (shadow entry, acted_on=false), scores it 30 minutes later with the pre-registered direction measure, and updates monitors, notifications and a dashboard.
Tracked rules (frozen, identical to the tested code; replay check reproduces the research events with 100% direction agreement):
- fix_reversal (H-002): London 4 PM fix, prior 30-minute move >= 3 pips, call the reversal. Claimed hit rate 53%. About 960 events (~1.3 years) for a clean read.
- reversal_1500 (H-014): 15:00 NY, prior 30-minute move >= 1.5x typical, call the reversal. Claimed 54% (shrunk from 57.3%, best-of-24-hours). About 150 events a year, so ~2-4 years for a clean read.
Only events from 2026-12-12 onward count (never used in any test). A prediction written more than 10 minutes after its decision time is flagged UNOFFICIAL and excluded from the score.
## Use
python3 scripts/phase5_tick.py --data "/path/to/*{pair}_1m_*.csv"      # run every few minutes from any scheduler on the machine that receives the files
python3 scripts/phase5_replay_check.py 2025-07-01                       # plumbing check on past data (NOT evidence)
Outputs: forex_phase5_live.db (Phase 2 ledger), forex_phase5_scores.jsonl (hash-chained scorebook), phase5_notifications.jsonl, phase5_dashboard.html.
## Monitors
- Page-Hinkley: alarms if the hit rate falls below the claimed rate (calibrated: ~4% false alarm per 1,000 events, ~99% detection of a drop 53% -> 45%).
- SPRT: sequential "edge vs no edge" signal. A guide, not the verdict; the verdict waits for the sample size above.
## Limits
- File-drop feed: it needs a source that writes the 1-minute CSVs (same columns as the research data). This environment cannot reach broker or data servers, so I could not test a real live connection.
- Notifications go to a log file and the console. Add a sink (a function taking one dict) to forward them to email/Telegram on a machine with access.
- Tamper-evident, not tamper-proof: record the head hashes shown on the dashboard somewhere outside the files.
- Shadow tracking measures direction at mid prices; a good score still would not prove an after-cost edge.
Tests: python3 -m pytest tests/test_phase5.py

## Update: full rule library and discovery lane
Library (forex_phase5/library.py): 16 shadow rules = every model from Families 8-13. Tiers: promising (fix reversal H-002, 15:00 reversal H-014), unstable (zone return), controls (the rest: fix 15m variant, A1, A2, round numbers, Donchian, M2-M6, key levels D1/H4, trend-pullback 1R). Controls are registered as T-xxx hypotheses because retired ids cannot predict.
Each rule's detector sees only data known at the time (complete minutes; higher-timeframe bars only when finished) and is scored with the same outcome definition as its research test, plus gross and net pips at executable bid/ask.
Verification (scripts/phase5_library_check.py): on 57 sampled days all 16 rules reproduce the research events (about 1,900; 2 extra live events not traced), and 60 sampled signals are absent before and present just after their decision time.
Dashboard: grouped by tier, with BH-corrected q-values across all 16 rules; the early-evidence flag needs q<0.05, n>=100, hit rate above 50%.
Needs: at least 90 days of 1-minute history in the files you point --data at (the detectors look back 75 days), the tier-1 news calendar extended past today (the M15 models and trend-pullback pause when it runs out; calendar now ends 2026-12-18), and a tick at least every 5 minutes.
Discovery lane (forex_phase5/discovery.py, scripts/phase5_discovery.py): scans 357 fixed probes (window x pair x feature value). A lead needs n>=100, BH q<0.05, the same direction in both halves; 'strong' also needs p x cumulative search burden < 0.05. Leads go to the Phase 4 idea queue as 'analysis' proposals and wait for a human; nothing can approve itself. Every scan adds to a hash-chained search log, so the burden only grows (now 427). Forward scans use only data from 2026-12-12 on; history scans are exploration only. In simulation about 8% of pure-noise scans produce a lead (nominal 5%) and none produce a 'strong' one.
First scan: history 2020-03..2023-12 found 0 leads.
Family 15 (new literature models) is drafted in preregistration/family15_v0.1_DRAFT.md and has NOT been run; it needs your approval.

## Audit re-scoring (Dukascopy), added 1 Jan 2027
`.github/workflows/audit-rescore.yml` runs three times a day. For every UTC day up to two days ago that has not been audited yet, it re-scores each logged call on Dukascopy prices
(`forex_phase5/audit.py`, `scripts/audit_rescore.py`) and appends live-vs-Dukascopy results to `audit_scorebook.jsonl` on the separate `audit` branch, with `summary.md` shown on the dashboard as "Clock check".
It never reads or writes anything except the live record (read-only) and the audit branch. The live scorebook is never changed; if the two feeds disagree, that is reported, not corrected.
