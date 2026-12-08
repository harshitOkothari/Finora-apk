# Pushes Finora to https://github.com/harshitOkothari/Finora
#   .\push-to-github.ps1          normal push (keeps history, use for every later update)
#   .\push-to-github.ps1 -Force   REPLACES everything on GitHub with this folder (use when GitHub has an old version)
# (If PowerShell blocks scripts, run once:  Set-ExecutionPolicy -Scope CurrentUser RemoteSigned)
param([switch]$Force)
$repo = "https://github.com/harshitOkothari/Finora.git"

if (-not (Test-Path ".github/workflows/android.yml")) {
    Write-Host "Run this inside the finora folder, the one that contains .github and android." -ForegroundColor Red
    exit 1
}
if (-not (Test-Path ".git")) { git init; git branch -M main }
if (git remote) { git remote set-url origin $repo } else { git remote add origin $repo }

git add -A
git status --short
$msg = Read-Host "Commit message (press Enter for 'Update Finora')"
if (-not $msg) { $msg = "Update Finora" }
git commit -m $msg

if ($Force) {
    Write-Host "Replacing everything on GitHub with this folder..." -ForegroundColor Yellow
    git push -u origin main --force
} else {
    git push -u origin main
}

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "Push was rejected. GitHub has a different version. To replace it with this folder run:" -ForegroundColor Red
    Write-Host "  .\push-to-github.ps1 -Force"
    exit 1
}
Write-Host ""
Write-Host "Pushed. The APK is being built now (5 to 10 minutes):" -ForegroundColor Green
Write-Host "  https://github.com/harshitOkothari/Finora/actions"
Write-Host "When it shows a green tick, download Finora.apk from:"
Write-Host "  https://github.com/harshitOkothari/Finora/releases"
