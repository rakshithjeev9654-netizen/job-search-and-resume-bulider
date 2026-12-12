# Run this ONCE to create a Desktop shortcut for the MBA Job Hub
# Usage: powershell -ExecutionPolicy Bypass -File create_shortcut.ps1

$ScriptDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$VbsPath    = Join-Path $ScriptDir "MBA Job Hub.vbs"
$Desktop    = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $Desktop "MBA Job Hub.lnk"

$WshShell = New-Object -ComObject WScript.Shell
$shortcut = $WshShell.CreateShortcut($ShortcutPath)
$shortcut.TargetPath       = "wscript.exe"
$shortcut.Arguments        = "`"$VbsPath`""
$shortcut.WorkingDirectory = $ScriptDir
$shortcut.Description      = "MBA Job Hub — Rakshith S J"
$shortcut.WindowStyle      = 1

# Use a Python/browser icon if available, else default
$iconCandidates = @(
    "$env:ProgramFiles\Python312\python.exe",
    "$env:ProgramFiles\Python311\python.exe",
    "$env:LocalAppData\Programs\Python\Python312\python.exe",
    "$env:LocalAppData\Programs\Python\Python311\python.exe"
)
foreach ($ic in $iconCandidates) {
    if (Test-Path $ic) { $shortcut.IconLocation = "$ic, 0"; break }
}

$shortcut.Save()

Write-Host ""
Write-Host " Desktop shortcut created: $ShortcutPath" -ForegroundColor Green
Write-Host " Double-click 'MBA Job Hub' on your Desktop to launch the app." -ForegroundColor Cyan
Write-Host ""
