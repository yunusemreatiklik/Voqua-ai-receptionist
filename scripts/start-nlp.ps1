param(
    [string]$ModelPath = 'D:\Downloads\voqua-booking-v3\data\research_eval\clinc_intent.joblib',
    [switch]$External
)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (-not (Test-Path -LiteralPath $ModelPath -PathType Leaf)) {
    throw "Model not found: $ModelPath. Locate the original locally trained clinc_intent.joblib and pass -ModelPath."
}
if (-not (Test-Path .\.venv\Scripts\python.exe)) { throw 'Run scripts/setup.ps1 first.' }
& .\.venv\Scripts\python.exe -m pip install -r requirements-nlp.txt
if ($LASTEXITCODE -ne 0) { throw 'NLP dependency installation failed.' }
$env:VOQUA_CLINC_MODEL = (Resolve-Path -LiteralPath $ModelPath).Path
$env:VOQUA_OLLAMA = '0'
& .\.venv\Scripts\python.exe -m research.check_clinc
if ($LASTEXITCODE -ne 0) { throw 'CLINC artifact verification failed.' }
& (Join-Path $PSScriptRoot 'start-v3.ps1') -External:$External
