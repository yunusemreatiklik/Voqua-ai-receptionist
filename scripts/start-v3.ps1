param([switch]$External, [switch]$Ollama)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if ($External) {
    $env:CALENDAR_MODE = 'calcom'
    $env:BOOKING_DB = Join-Path (Get-Location) 'data/calcom-v3.sqlite3'
    $env:CALCOM_EVENT_TYPE_ID = Read-Host 'Dedicated test event type ID'
    $env:CALCOM_TEST_EMAIL = Read-Host 'Your controlled test email'
} else {
    $env:CALENDAR_MODE = 'local'
    $env:BOOKING_DB = Join-Path (Get-Location) 'data/local-v3.sqlite3'
}
if ($Ollama) { $env:VOQUA_OLLAMA = '1'; $env:VOQUA_OLLAMA_MODEL = 'qwen2.5:3b' } else { $env:VOQUA_OLLAMA = '0' }
& (Join-Path $PSScriptRoot 'run.ps1')
