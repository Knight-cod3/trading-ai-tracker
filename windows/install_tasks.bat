@echo off
REM Creates three scheduled tasks (they run while you are logged in and the PC is awake). Run once.
set HERE=%~dp0
schtasks /Create /F /SC MINUTE /MO 5 /TN "ForexShadowTick" /TR "\"%HERE%run_tick.bat\""
schtasks /Create /F /SC DAILY /ST 18:30 /TN "ForexNightlyReport" /TR "\"%HERE%run_nightly.bat\""
schtasks /Create /F /SC WEEKLY /D SUN /ST 12:00 /TN "ForexWeeklyDiscovery" /TR "\"%HERE%run_discovery_weekly.bat\""
echo.
echo Keeping the PC awake while plugged in (stops sleep, so the feed has no gaps):
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
echo Done. To remove later: schtasks /Delete /TN "ForexShadowTick" /F  (and the other two names).
pause
