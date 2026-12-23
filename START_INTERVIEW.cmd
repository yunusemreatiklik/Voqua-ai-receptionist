@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install --no-index --disable-pip-version-check -r requirements-dev.txt >nul 2>&1
if errorlevel 1 (
    echo Installing required Python packages...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements-dev.txt
    if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" scripts\smoke_http.py
if errorlevel 1 goto fail
".venv\Scripts\python.exe" scripts\interview_demo.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup or startup failed. Review the error above before the interview.
pause
exit /b 1
