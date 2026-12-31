@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First run: double-click setup_windows.bat to install dependencies.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m streamlit run insight_app.py --server.address=127.0.0.1 --browser.gatherUsageStats=false --theme.base=light --theme.primaryColor="#167c80"
if errorlevel 1 echo Launch failed. Check the terminal message above.
pause
