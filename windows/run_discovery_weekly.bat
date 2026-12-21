@echo off
REM Weekly forward discovery scan (data from 2026-12-12 on). Leads go to the idea queue for you to review; nothing is approved automatically.
cd /d "%~dp0.."
if not exist logs mkdir logs
echo ==== %date% %time% ==== >> logs\discovery.log
.venv\Scripts\python.exe scripts\phase5_discovery.py --data "data/live/{pair}_1m_live.csv" --mode forward >> logs\discovery.log 2>&1
