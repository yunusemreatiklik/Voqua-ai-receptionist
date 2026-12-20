$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (-not (Test-Path .\.venv\Scripts\python.exe)) { throw 'Run setup.ps1 first' }
& .\.venv\Scripts\python.exe -m uvicorn app.server:app --host 127.0.0.1 --port 8000 --no-access-log
