# MBA Job Hub — Auto-launch script
# Double-click launch.bat  OR  run:  powershell -ExecutionPolicy Bypass -File launch.ps1

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host ""
Write-Host "  ======================================" -ForegroundColor Cyan
Write-Host "   MBA Job Hub — Rakshith S J" -ForegroundColor Cyan
Write-Host "  ======================================" -ForegroundColor Cyan
Write-Host ""

# ── Resolve Python ────────────────────────────────────────────────────────────
$Python = $null
foreach ($cmd in @("python", "python3", "py")) {
    try {
        $v = & $cmd --version 2>&1
        if ($v -match "Python 3") { $Python = $cmd; break }
    } catch {}
}
if (-not $Python) {
    Write-Host " ERROR: Python 3 not found. Install from https://python.org" -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}
Write-Host " Using: $Python" -ForegroundColor Gray

# ── Install requirements if streamlit missing ─────────────────────────────────
$hasStreamlit = & $Python -c "import streamlit" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host " Installing packages from requirements.txt..." -ForegroundColor Yellow
    & $Python -m pip install -r "$ScriptDir\requirements.txt" --quiet
}

# ── Find a free port ──────────────────────────────────────────────────────────
$Port = 8501
foreach ($p in @(8501, 8502, 8503, 8504, 8505)) {
    $used = netstat -ano 2>$null | Select-String ":$p "
    if (-not $used) { $Port = $p; break }
}
Write-Host " Port: $Port" -ForegroundColor Gray

# ── Start Streamlit as background job ────────────────────────────────────────
$job = Start-Job -ScriptBlock {
    param($py, $dir, $port)
    Set-Location $dir
    & $py -m streamlit run app.py `
        --server.port $port `
        --server.headless true `
        --browser.gatherUsageStats false `
        --server.fileWatcherType none 2>&1
} -ArgumentList $Python, $ScriptDir, $Port

Write-Host " Waiting for server..." -ForegroundColor Yellow

# ── Poll until the server responds ───────────────────────────────────────────
$url     = "http://localhost:$Port"
$ready   = $false
$timeout = 30   # seconds
$elapsed = 0

while (-not $ready -and $elapsed -lt $timeout) {
    Start-Sleep -Seconds 1
    $elapsed++
    try {
        $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
        if ($r.StatusCode -eq 200) { $ready = $true }
    } catch {}
}

if (-not $ready) {
    Write-Host " Server did not start in time. Try running manually:" -ForegroundColor Red
    Write-Host "   streamlit run app.py" -ForegroundColor White
    Read-Host "Press Enter to exit"
    exit 1
}

# ── Open browser ──────────────────────────────────────────────────────────────
Write-Host " Opening $url ..." -ForegroundColor Green
Start-Process $url

Write-Host ""
Write-Host " App is live at $url" -ForegroundColor Green
Write-Host " Press Ctrl+C or close this window to stop." -ForegroundColor Gray
Write-Host ""

# ── Keep alive until user closes ─────────────────────────────────────────────
try {
    while ($true) {
        Start-Sleep -Seconds 5
        $state = Get-Job -Id $job.Id -ErrorAction SilentlyContinue
        if ($state -and $state.State -ne "Running") { break }
    }
} finally {
    Stop-Job -Job $job -ErrorAction SilentlyContinue
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}

Write-Host " Server stopped." -ForegroundColor Yellow
