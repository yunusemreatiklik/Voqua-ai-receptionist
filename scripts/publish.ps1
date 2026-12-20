# Explicitly optional. Review contents before running. Creates a PRIVATE repository.
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (-not (Get-Command git -ErrorAction SilentlyContinue) -or -not (Get-Command gh -ErrorAction SilentlyContinue)) { throw 'Install Git and GitHub CLI first.' }
if (Test-Path .git) { throw 'Existing Git repository found. Review it manually; this script does not overwrite.' }
gh auth status
if ($LASTEXITCODE -ne 0) { throw 'Run gh auth login first.' }
$Agree = Read-Host 'Create a new PRIVATE GitHub repository from this folder? Type YES'
if ($Agree -cne 'YES') { return }
git init -b main
if ($LASTEXITCODE -ne 0) { throw 'Git init failed' }
git add .
if ($LASTEXITCODE -ne 0) { throw 'Git add failed' }
git status --short
$Confirm = Read-Host 'Review staged files. No .env, credentials or database should appear. Type YES to commit and push'
if ($Confirm -cne 'YES') { return }
git commit -m 'Build inbound-call booking exercise'
if ($LASTEXITCODE -ne 0) { throw 'Git commit failed; configure git user name/email if needed' }
gh repo create voqua-booking-demo-v3 --private --source . --remote origin --push
if ($LASTEXITCODE -ne 0) { throw 'Repository creation or push failed. Inspect Git/GitHub CLI output.' }
gh repo view --web
