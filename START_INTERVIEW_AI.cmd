@echo off
setlocal
cd /d "%~dp0"
if not exist "models\clinc_intent.joblib" (
    echo Missing original CLINC model. Extract the entire private ZIP.
    goto fail
)
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install --no-index --disable-pip-version-check -r requirements-dev.txt -r requirements-nlp.txt >nul 2>&1
if errorlevel 1 (
    echo Installing required Python and model packages...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements-dev.txt -r requirements-nlp.txt
    if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" scripts\smoke_model_http.py
if errorlevel 1 goto fail
".venv\Scripts\python.exe" scripts\interview_demo.py --bundled-model
if errorlevel 1 goto fail
exit /b 0
:fail
echo Model setup or verification failed. Do not claim AI mode is active.
echo START_INTERVIEW.cmd launches the separate rules-only fallback.
pause
exit /b 1
