@echo off
setlocal
cd /d "%~dp0"
set "CLINC_FLAG="
if exist "models\clinc_intent.joblib" set "CLINC_FLAG=--bundled-model"
if not exist ".venv-voice\Scripts\python.exe" (
    py -3.12 -m venv .venv-voice
    if errorlevel 1 goto fail
)
".venv-voice\Scripts\python.exe" -m pip install --no-index --disable-pip-version-check -r requirements-voice.txt >nul 2>&1
if errorlevel 1 (
    echo Installing voice demo dependencies. Internet required for first setup.
    ".venv-voice\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements-voice.txt
    if errorlevel 1 goto fail
)
echo First launch may download public Whisper and Kokoro weights. No paid APIs.
".venv-voice\Scripts\python.exe" scripts\interview_demo.py %CLINC_FLAG% --voice --allow-voice-download
if errorlevel 1 goto fail
exit /b 0
:fail
echo Voice setup failed. Keep START_INTERVIEW_AI.cmd as the independent text fallback.
pause
exit /b 1
