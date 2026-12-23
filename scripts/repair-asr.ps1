param(
    [string]$OldProject,
    [string]$DataRoot,
    [string]$MatchesFile,
    [string]$Model = 'base.en',
    [switch]$DecodeOnly,
    [switch]$AllowDownload
)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
# Use an isolated virtual environment for compatible speech dependencies.
$py = Join-Path (Get-Location) '.venv-asr\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) {
    & py -3.12 -m venv .venv-asr
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 environment creation failed.' }
}
& $py -m pip install --disable-pip-version-check -r requirements-asr.txt
if ($LASTEXITCODE -ne 0) { throw 'ASR dependency installation failed.' }
# Run a real decoder preflight before testing transcription.
& $py -m research.asr_compat
if ($LASTEXITCODE -ne 0) { throw 'Actual audio decoder preflight failed.' }
Write-Host 'Decoder compatibility is now verified. This alone is not speech recognition accuracy.'
if ($DecodeOnly) { return }
# Run the fixed synthetic speech recognition sample.
$demoFlags = @('--model', $Model, '--verify-sample')
if ($AllowDownload) { $demoFlags += '--allow-model-download' }
& $py -m research.asr_demo @demoFlags
if ($LASTEXITCODE -ne 0) {
    throw 'Speech demo did not pass. If model weights are missing, rerun with -AllowDownload to fetch base.en explicitly.'
}


# Ask for existing public audio data only if a pilot was requested.
if (-not $DataRoot -and -not $OldProject) {
    $OldProject = Read-Host 'Old project folder containing data\public and data\research_eval (blank skips the pilot)'
    if (-not $OldProject) { return }
}
if (-not $DataRoot) { $DataRoot = Join-Path $OldProject 'data\public' }
if (-not $MatchesFile) {
    if (-not $OldProject) { throw 'Specify -MatchesFile alongside -DataRoot.' }
    $MatchesFile = Join-Path $OldProject 'data\research_eval\matches.json'
}
if (-not (Test-Path -LiteralPath $DataRoot -PathType Container)) { throw 'Original audio directory not found.' }
if (-not (Test-Path -LiteralPath $MatchesFile -PathType Leaf)) { throw 'Original matches.json not found.' }
$DataRoot = (Resolve-Path -LiteralPath $DataRoot).Path
$MatchesFile = (Resolve-Path -LiteralPath $MatchesFile).Path
# Evaluate a small per-accent sample and keep results separate from original data.
$flags = @('asr', '--model', $Model, '--per-accent', '1', '--data-root', $DataRoot, '--matches-file', $MatchesFile, '--output-dir', (Join-Path (Get-Location) 'data\asr_repair'))
if ($AllowDownload) { $flags += '--allow-model-download' }
& $py -m research.voqua_eval @flags
if ($LASTEXITCODE -ne 0) { throw 'ASR pilot incomplete. Inspect the new report; do not claim recognition passed.' }
Write-Host 'Pilot completed. Read the new report in data\asr_repair; original data has not been edited.'
