@echo off
REM Downloads Dukascopy 1-minute history for one or more years to data\history (resumable: run it again to retry failed days).
REM Usage: windows\download_history.bat 2015 2019      (from-year to-year; pairs EURUSD GBPUSD USDJPY)
cd /d "%~dp0.."
if "%~2"=="" (echo Usage: windows\download_history.bat FROM_YEAR TO_YEAR & exit /b 1)
for %%P in (EURUSD GBPUSD USDJPY) do (
  for /L %%Y in (%1,1,%2) do (
    echo Downloading %%P %%Y ...
    .venv\Scripts\python.exe scripts\history_download_dukascopy.py --pair %%P --year %%Y --budget-min 600
  )
)
echo Done. Files are in data\history. Failed days are listed in the .failed.txt files; run this again to retry them.
pause
