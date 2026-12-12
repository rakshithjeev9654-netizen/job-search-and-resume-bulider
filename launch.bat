@echo off
title MBA Job Hub — Rakshith S J

:: ── Find Python ──────────────────────────────────────────────────────────────
set PYTHON=
for %%P in (python python3) do (
    if not defined PYTHON (
        where %%P >nul 2>&1 && set PYTHON=%%P
    )
)
if not defined PYTHON (
    echo ERROR: Python not found in PATH.
    echo Please install Python and make sure it is added to PATH.
    pause
    exit /b 1
)

:: ── Install requirements if needed ───────────────────────────────────────────
%PYTHON% -c "import streamlit" >nul 2>&1
if errorlevel 1 (
    echo Installing required packages...
    %PYTHON% -m pip install -r "%~dp0requirements.txt" --quiet
)

:: ── Pick a free port ─────────────────────────────────────────────────────────
set PORT=8501
netstat -ano | find ":%PORT% " >nul 2>&1
if not errorlevel 1 set PORT=8502
netstat -ano | find ":%PORT% " >nul 2>&1
if not errorlevel 1 set PORT=8503

:: ── Launch Streamlit in background ───────────────────────────────────────────
cd /d "%~dp0"
start "" /B %PYTHON% -m streamlit run app.py ^
    --server.port %PORT% ^
    --server.headless true ^
    --browser.gatherUsageStats false ^
    --server.fileWatcherType none

:: ── Wait for server to be ready, then open browser ───────────────────────────
echo Starting MBA Job Hub on port %PORT%...
:WAIT
timeout /t 1 /nobreak >nul
%PYTHON% -c "import urllib.request; urllib.request.urlopen('http://localhost:%PORT%')" >nul 2>&1
if errorlevel 1 goto WAIT

start "" "http://localhost:%PORT%"
echo.
echo  App is running at http://localhost:%PORT%
echo  Close this window to stop the app.
echo.

:: ── Keep window open so the server stays alive ───────────────────────────────
:KEEPALIVE
timeout /t 5 /nobreak >nul
%PYTHON% -c "import urllib.request; urllib.request.urlopen('http://localhost:%PORT%')" >nul 2>&1
if not errorlevel 1 goto KEEPALIVE

echo Server stopped. Press any key to exit.
pause >nul
