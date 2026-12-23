@echo off
setlocal
cd /d "%~dp0"
set "CLINC_FLAG="
if exist "models\clinc_intent.joblib" set "CLINC_FLAG=--bundled-model"
if not exist ".venv-voice\Scripts\python.exe" (
    echo Run START_INTERVIEW_VOICE.cmd once to install the base environment.
    pause
    exit /b 1
)
set "VOQUA_STT_DEVICE=auto"
echo Using CUDA automatically when GPU startup probe passes, otherwise CPU.
".venv-voice\Scripts\python.exe" -u scripts\interview_demo.py %CLINC_FLAG% --voice
if errorlevel 1 (
    echo Startup failed. Please send the terminal output.
    pause
    exit /b 1
)
