@echo off
REM One-time setup: creates a private Python environment next to the project and installs what it needs.
cd /d "%~dp0.."
where py >nul 2>nul || (echo Python is not installed. Install Python 3.12 or newer from python.org and tick "Add python.exe to PATH". & pause & exit /b 1)
py -3 -m venv .venv || (echo Could not create the environment & pause & exit /b 1)
call .venv\Scripts\python.exe -m pip install --upgrade pip
call .venv\Scripts\python.exe -m pip install numpy pandas scipy scikit-learn tzdata pytest || (echo Install failed & pause & exit /b 1)
if not exist data\live mkdir data\live
for %%P in (eurusd gbpusd usdjpy) do if not exist data\live\%%P_1m_live.csv copy /y data\seed\%%P_1m_live.csv data\live\ >nul
echo Copied starting price history into data\live.
echo.
echo Running the test suite (takes about a minute)...
call .venv\Scripts\python.exe -m pytest -q tests
echo.
echo Setup finished. Next: README_WINDOWS.md step 3.
pause
