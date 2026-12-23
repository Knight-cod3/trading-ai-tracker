@echo off
REM Fetch new candles, then run the shadow tracker once. Scheduled every 5 minutes.
cd /d "%~dp0.."
if not exist logs mkdir logs
echo ==== %date% %time% ==== >> logs\tick.log
.venv\Scripts\python.exe scripts\phase5_active.py >> logs\tick.log 2>&1 || exit /b 0
.venv\Scripts\python.exe scripts\phase5_fetch_twelvedata.py >> logs\tick.log 2>&1
.venv\Scripts\python.exe scripts\check_ready.py >> logs\tick.log 2>&1 && .venv\Scripts\python.exe scripts\phase5_tick.py --data "data/live/{pair}_1m_live.csv" >> logs\tick.log 2>&1
