# Running the shadow tracker on Windows

This is research tracking only. It never trades and gives no trade recommendations.

## One-time setup
1. **Python.** Install Python 3.12+ from python.org. Tick "Add python.exe to PATH".
2. **Unzip** this project to a plain folder, e.g. `C:\forex_research` (not OneDrive, not Program Files).
3. **Double-click `windows\setup.bat`.** It builds a private environment, installs packages and runs the tests. All tests should pass.
4. **(Skip: no account needed.)** Old OANDA step, not available in every country: (free, no money needed): create a "fxTrade Practice" account on oanda.com, then in the account's API / "Manage API Access" page generate a personal token.
5. **Store the token as an environment variable, never in a file.** Open Command Prompt and run:
   `setx OANDA_TOKEN "paste-your-token-here"`
   then close the window and open a new one. (Practice is the default. For a live-account token also run `setx OANDA_ENV live`; practice is enough and recommended.)
6. **First fetch (manual test).** In a new Command Prompt:
   ```
   cd C:\forex_research
   .venv\Scripts\python.exe scripts\phase5_fetch_dukascopy.py
   ```
   It downloads about 120 days of 1-minute data for EURUSD, GBPUSD, USDJPY into `data\live\`. If it prints an authorization or host error, tell me the message; I could not test the real service from my sandbox.
7. **First tick (manual test).**
   ```
   .venv\Scripts\python.exe scripts\phase5_tick.py --data "data/live/{pair}_1m_live.csv"
   ```
   Open `phase5_dashboard.html` in your browser.
8. **Automate.** Double-click `windows\install_tasks.bat`. It creates: a 5-minute fetch+tick task, a daily 18:30 validation report, and a weekly forward discovery scan. It also stops the PC sleeping while plugged in.
9. **Start the clocks only when you mean it.** The first run of `scripts\phase6_report.py` registers the 90-day stage clocks. The scheduled nightly task does this, so run step 8 only when you want live tracking to officially begin.

## Keep in mind
- **The PC must be on and awake during the four windows** (NY time: 20-24, 02-05, 07-09, 10-12). Gaps cause missed or "unofficial" (late-logged) signals, which are excluded from scores. The kill switch halts new predictions if the feed goes stale.
- **Price source differs from research.** OANDA spreads and prices are not Dukascopy's, so net pips are not directly comparable. Keep `data\live\` OANDA-only.
- **Needs 90+ days of history** to start (the backfill provides 120).
- **News calendar** covers until 2027-12-17. Extend it in late 2027 (`scripts\build_events_live.py`). BoE/FOMC 2027 dates are provisional.
- **Emergency stop:** create an empty file named `HALT` in the project folder. Only you can resume (delete it and follow README_phase6).
- **Logs:** `logs\tick.log`, `logs\nightly.log`, `logs\discovery.log`.
- **Remove automation:** `schtasks /Delete /TN "ForexShadowTick" /F` (also `ForexNightlyReport`, `ForexWeeklyDiscovery`).
- Reading results: `phase5_dashboard.html` (live standings) and `phase6_validation_report.md`. A rule is only a candidate after passing every gate over 90+ days, and only you can promote it.
