@echo off
REM Nightly validation report and session review.
cd /d "%~dp0.."
if not exist logs mkdir logs
echo ==== %date% %time% ==== >> logs\nightly.log
.venv\Scripts\python.exe scripts\phase6_report.py >> logs\nightly.log 2>&1
