@echo off
title KomiksGid - launch
REM ============================================================
REM  Launch the "KomiksGid" website. Just double-click this file.
REM ============================================================

cd /d "%~dp0"

REM --- 1. Find Python (try py, then python) ---
set "PY="
where py >NUL 2>&1 && set "PY=py"
if not defined PY ( where python >NUL 2>&1 && set "PY=python" )

if not defined PY (
    echo.
    echo [ERROR] Python is not installed.
    echo.
    echo 1^) Open https://www.python.org/downloads/
    echo 2^) Download Python 3 and run the installer.
    echo 3^) IMPORTANT: tick the box "Add python.exe to PATH".
    echo 4^) After install, run this file again.
    echo.
    pause
    exit /b 1
)

echo Using Python: %PY%
%PY% --version

REM --- 2. Install dependencies if missing ---
%PY% -c "import flask, waitress" 2>NUL
if errorlevel 1 (
    echo.
    echo Installing required libraries, please wait...
    %PY% -m pip install --upgrade pip
    %PY% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo [ERROR] Failed to install libraries.
        echo Check your internet connection and try again.
        echo.
        pause
        exit /b 1
    )
)

REM --- 3. Settings ---
set "SECRET_KEY=change-me-to-a-long-random-string"
set "PORT=8000"

echo.
echo ============================================================
echo  Site is starting: http://localhost:%PORT%
echo  The browser will open automatically.
echo  To stop the site - close this window or press Ctrl+C.
echo ============================================================
echo.

REM --- 4. Open the browser after 3 seconds ---
start "" /min cmd /c "timeout /t 3 >NUL & start http://localhost:%PORT%"

REM --- 5. Start the server ---
cd src
%PY% wsgi.py

echo.
echo Server stopped.
pause
