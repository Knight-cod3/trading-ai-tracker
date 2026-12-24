# Running the shadow tracker on Windows

Research tracking only. It never trades and gives no trade recommendations. Live prices come from Twelve Data (free key). The starting history is Dukascopy research data, so the series mixes two sources: small price differences at the join are possible.

## One-time setup
1. **Python.** Install Python 3.12+ from python.org. Tick "Add python.exe to PATH".
2. **Unzip** this project to a plain folder, e.g. `C:\forex_research` (not OneDrive, not Program Files).
3. **Double-click `windows\setup.bat`.** It builds a private environment, copies the starting price history (data\seed, through 2026-12-11) into `data\live`, installs packages and runs the tests. All tests should pass.
4. **Twelve Data key.** Free key from twelvedata.com (email sign-up). Save it as a user environment variable (never in a file, never in a chat):
   `setx TWELVE_DATA_KEY "paste-your-key-here"` then close and reopen Command Prompt. Then fetch once by hand:
   ```
   cd C:\forex_research
   .venv\Scripts\python.exe scripts\phase5_fetch_twelvedata.py
   ```
   The first run catches up from 2026-12-11 (about 12 requests, ~2 minutes). Twelve Data gives mid prices only; the tracker adds an assumed half-spread, so net pips are approximate. Free limit is ~800 credits/day; the tracker rests during market-closed hours and two quiet spells (NY 12:30-14:30 and 16:45-19:30) to stay under it.
5. **First tick (manual test).**
   ```
   .venv\Scripts\python.exe scripts\check_ready.py
   .venv\Scripts\python.exe scripts\phase5_tick.py --data "data/live/{pair}_1m_live.csv"
   ```
   `check_ready` must say the data reaches within ~3 days of today. If it doesn't, repeat step 4 a few times. Then open `phase5_dashboard.html` in your browser.
6. **Automate.** Double-click `windows\install_tasks.bat`. It creates a 5-minute fetch+tick task, a daily 18:30 report and a weekly discovery scan, and stops the PC sleeping while plugged in.
7. **Start the clocks only when you mean it.** The first run of `scripts\phase6_report.py` (the nightly task) starts the 90-day stage clocks, so do step 6 when you want live tracking to officially begin.

## Keep in mind
- **The PC must be on and awake during the four windows** (NY time: 20-24, 02-05, 07-09, 10-12). Gaps cause missed or "unofficial" (late-logged) signals, which are excluded from scores. The kill switch halts new predictions if the feed goes stale (more than ~15 minutes behind).
- **Twelve Data may lag a minute or two and has not been tested from my sandbox.** If the status page keeps saying BLIND during market hours, tell me.
- **News calendar** covers until 2027-12-17. Extend it in late 2027 (`scripts\build_events_live.py`). BoE/FOMC 2027 dates are provisional.
- **Emergency stop:** create an empty file named `HALT` in the project folder. Only you can resume (delete it and see README_phase6).
- **Logs:** `logs\tick.log`, `logs\nightly.log`, `logs\discovery.log`.
- **Remove automation:** `schtasks /Delete /TN "ForexShadowTick" /F` (also `ForexNightlyReport`, `ForexWeeklyDiscovery`).
- Results: `phase5_dashboard.html` and `phase6_validation_report.md`. A rule only becomes a candidate after passing every gate over 90+ days, and only you can promote it.
- Do not run this and the GitHub tracker at the same time; keep one source of truth.

## Status report ("weather report")
Every tick writes a plain-English status: `phase5_status.txt` and `phase5_status.html` (double-click `windows\status.bat` to read it). It says whether the tracker is WATCHING, WAITING, QUIET, BLIND or HALTED and why, what it is waiting on, progress toward evidence, the next news event and what needs you. It is also the top of the dashboard and its own page on the GitHub site.

## Downloading history (for the replication test)
`windows\download_history.bat 2015 2019` downloads Dukascopy minute data for those years to `data\history` (about 313 days per pair-year; resumable; failed days are listed in `*.failed.txt` and retried on the next run). Dukascopy throttles cloud servers heavily (a test on GitHub got about 2 days per 12 minutes), so run this on your home connection. Try one year first and time it.
