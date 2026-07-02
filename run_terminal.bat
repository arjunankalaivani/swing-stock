@echo off
title Swing Stock Catalyst Terminal Launcher
echo ========================================================
echo   SWING STOCK CATALYST TERMINAL LAUNCHER
echo ========================================================
echo.

:: Check for Python installation
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in your system PATH variable.
    echo Please install Python 3.10+ from https://www.python.org/downloads/
    echo Make sure to check the box "Add Python to PATH" during installation.
    echo.
    pause
    exit /b
)

echo [1/3] Verifying and installing library dependencies...
python -m pip install -r requirements.txt --quiet
if %errorlevel% neq 0 (
    echo [WARNING] Dependency installation encountered a warning. Attempting to continue...
)

echo [2/3] Starting Flask Application Server...
:: Launch server.py in a separate console window so this loader can proceed
start "Swing Stock Catalyst Server" cmd /k "python server.py"

echo [3/3] Launching web interface in your default browser...
timeout /t 2 /nobreak >nul
start http://127.0.0.1:5000

echo.
echo ========================================================
echo Terminal successfully started!
echo You can minimize this window. Close it to shut down.
echo ========================================================
echo.
pause
