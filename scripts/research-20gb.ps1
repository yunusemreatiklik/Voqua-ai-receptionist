param([double]$MaxGB=20,[switch]$TextOnly)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$py = Join-Path (Get-Location) '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw 'Run setup.ps1 first' }
# Enforce the maximum research download budget before making requests.
if ($MaxGB -le 0 -or $MaxGB -gt 20) { throw 'Budget must be between 0 and 20 GB' }
$flags = @('--max-gb', "$MaxGB", '--out', 'data/public')
if (-not $TextOnly) { $flags += '--include-audio' }
# Download the selected public data and audit its text routing afterward.
& $py -m research.download_public @flags
if ($LASTEXITCODE -ne 0) { throw 'Download tool failed; see manifest' }
& $py -m research.audit_public
if ($LASTEXITCODE -ne 0) { throw 'Audit tool failed' }
