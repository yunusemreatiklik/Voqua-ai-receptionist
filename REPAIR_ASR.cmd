@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\repair-asr.ps1 %*
if errorlevel 1 (
    echo ASR repair or pilot reported an error. See the output above.
    pause
    exit /b 1
)
pause
