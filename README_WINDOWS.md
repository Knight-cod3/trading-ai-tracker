# Running the shadow tracker on Windows

Research tracking only. It never trades and gives no trade recommendations. Prices come from Dukascopy's free public feed (the same source as the research data): no account, no token.

## One-time setup
1. **Python.** Install Python 3.12+ from python.org. Tick "Add python.exe to PATH".
2. **Unzip** this project to a plain folder, e.g. `C:\forex_research` (not OneDrive, not Program Files).
3. **Double-click `windows\setup.bat`.** It builds a private environment, copies the starting price history (data\seed, through 2026-12-11) into `data\live`, installs packages and runs the tests. All tests should pass.
4. **First fetch (manual test).** In Command Prompt:
   ```
   cd C:\forex_research
   .venv\Scripts\python.exe scripts\phase5_fetch_dukascopy.py
   ```
   It downloads the days since 2026-12-11. Dukascopy sometimes answers "503 Service Unavailable" when busy. That is normal: it stops, saves what it got and continues next time.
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
- **Dukascopy's newest minutes may arrive late.** I could not measure how late from my sandbox. If the dashboard keeps showing a stale feed during market hours, tell me.
- **News calendar** covers until 2027-12-17. Extend it in late 2027 (`scripts\build_events_live.py`). BoE/FOMC 2027 dates are provisional.
- **Emergency stop:** create an empty file named `HALT` in the project folder. Only you can resume (delete it and see README_phase6).
- **Logs:** `logs\tick.log`, `logs\nightly.log`, `logs\discovery.log`.
- **Remove automation:** `schtasks /Delete /TN "ForexShadowTick" /F` (also `ForexNightlyReport`, `ForexWeeklyDiscovery`).
- Results: `phase5_dashboard.html` and `phase6_validation_report.md`. A rule only becomes a candidate after passing every gate over 90+ days, and only you can promote it.
- Do not run this and the GitHub tracker at the same time; keep one source of truth.

## Status report ("weather report")
Every tick writes a plain-English status: `phase5_status.txt` and `phase5_status.html` (double-click `windows\status.bat` to read it). It says whether the tracker is WATCHING, WAITING, QUIET, BLIND or HALTED and why, what it is waiting on, progress toward evidence, the next news event and what needs you. It is also the top of the dashboard and its own page on the GitHub site.
