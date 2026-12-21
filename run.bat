@echo off
setlocal
title Delivery Ledger - Running on http://127.0.0.1:5000

if not exist "venv\Scripts\activate.bat" (
    echo [ERROR] Virtual environment "venv" not found.
    echo Please run setup.bat first to install dependencies.
    pause
    exit /b 1
)

if not exist ".env" (
    echo [ERROR] Missing ".env" configuration file.
    echo Please run setup.bat or copy ".env.example" to ".env" and enter your MySQL settings.
    pause
    exit /b 1
)

call venv\Scripts\activate.bat

echo Checking MySQL database connection...
flask test-db
if errorlevel 1 (
    echo.
    echo [ERROR] MySQL is not reachable.
    echo Please start MySQL 8.0 Service or click "Start" next to MySQL in XAMPP Control Panel.
    pause
    exit /b 1
)

echo.
echo Starting Delivery Earnings and Payment Ledger System...
echo Open Chrome and visit: http://127.0.0.1:5000
echo Press CTRL + C in this window to stop the server safely.
echo.
python run.py
pause
