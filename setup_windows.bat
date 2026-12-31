@echo off
setlocal
cd /d "%~dp0"
echo INSIGHT AI 1.3.2 - first-time setup
echo This installs Python dependencies into a local .venv.
echo It requires internet for package downloads, but makes no model API calls.
echo Do not run inside your existing private INSIGHT AI project.
choice /C YN /M "Continue with setup"
if errorlevel 2 exit /b 0
if exist ".venv\Scripts\python.exe" goto deps
py -3.13 -c "import sys; assert sys.version_info[:2]==(3,13)" >nul 2>&1
if not errorlevel 1 (
  py -3.13 -m venv .venv
  if errorlevel 1 goto failed
  goto deps
)
python -c "import sys; assert sys.version_info[:2]==(3,13)" >nul 2>&1
if errorlevel 1 (
  echo Python 3.13 not found. Install from https://www.python.org/downloads/ and retry.
  goto failed
)
python -m venv .venv
if errorlevel 1 goto failed
:deps
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info[:2]==(3,13)"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" tools\verify_release.py
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m unittest -v test_v090 test_v093 test_v095 test_v096 test_v100 test_v110 test_v120 test_v121 test_v122 test_v123 test_v130 test_v131 test_v132
if errorlevel 1 goto failed
".venv\Scripts\python.exe" smoke_ui.py
if errorlevel 1 goto failed
echo Setup and offline UI checks passed. Double-click start_insight.bat.
pause
exit /b 0
:failed
echo Setup stopped. Read the error above; no model API calls were made.
pause
exit /b 1
