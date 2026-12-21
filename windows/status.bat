@echo off
REM Prints the latest status report (what the tracker is doing and waiting for).
cd /d "%~dp0.."
if exist phase5_status.txt (type phase5_status.txt) else (echo No status yet. The tracker has not run.)
pause
