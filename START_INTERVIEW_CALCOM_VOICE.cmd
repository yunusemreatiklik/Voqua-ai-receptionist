@echo off
setlocal
cd /d "%~dp0"
set "CLINC_FLAG="
if exist "models\clinc_intent.joblib" set "CLINC_FLAG=--bundled-model"
if not exist ".venv-voice\Scripts\python.exe" (
    echo Existing voice environment not found. Use the original voice launcher first.
    pause
    exit /b 1
)
echo Real Cal.com test mode. Only use your own dedicated test event and email.
set "CALCOM_EVENT_TYPE_ID="
set /p "CALCOM_EVENT_TYPE_ID=Dedicated test event numeric ID: "
if not defined CALCOM_EVENT_TYPE_ID exit /b 1
set "CALCOM_TEST_EMAIL="
set /p "CALCOM_TEST_EMAIL=Your own controlled test email: "
if not defined CALCOM_TEST_EMAIL exit /b 1
set "VOQUA_STT_DEVICE=auto"
".venv-voice\Scripts\python.exe" -u scripts\interview_demo.py %CLINC_FLAG% --voice --external-test
if errorlevel 1 (
    echo Startup failed. Please send terminal output, excluding secrets.
    pause
    exit /b 1
)
