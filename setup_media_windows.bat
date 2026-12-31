@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo First run setup_windows.bat to create the project environment.
 pause
 exit /b 1
)
echo Stop INSIGHT AI before installing optional media dependencies.
echo 1 - Voice transcription
echo 2 - PDF OCR
echo 3 - Both
choice /C 123 /M "Choose optional features"
if errorlevel 3 goto both
if errorlevel 2 goto ocr
set "MODE=voice"
goto setup
:ocr
set "MODE=ocr"
goto setup
:both
set "MODE=both"
:setup
".venv\Scripts\python.exe" tools\setup_media.py %MODE%
if errorlevel 1 echo Setup failed. Read the error above.
pause
