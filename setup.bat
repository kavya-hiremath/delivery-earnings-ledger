@echo off
setlocal
title Delivery Ledger - Windows First-Time Setup

echo ============================================================================
echo   Delivery Earnings and Payment Ledger System - First-Time Setup
echo ============================================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed or not added to PATH.
    echo Please install Python 3.11+ from https://www.python.org/downloads/
    echo IMPORTANT: Check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

echo [1/5] Checking virtual environment...
if not exist "venv" (
    python -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

call venv\Scripts\activate.bat

echo [2/5] Installing Python dependencies from requirements.txt...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install packages. Check your internet connection.
    pause
    exit /b 1
)

echo [3/5] Checking .env configuration...
if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo.
    echo [ACTION REQUIRED] A new ".env" file has been created from ".env.example".
    echo Please open ".env" in VS Code or Notepad, set:
    echo   1. FLASK_SECRET_KEY  ^(run: python -c "import secrets; print(secrets.token_hex(32))"^)
    echo   2. DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
    echo Make sure MySQL 8.0 or XAMPP MySQL/MariaDB is RUNNING and delivery_ledger_db exists!
    echo.
    pause
)

echo [4/5] Testing MySQL database connection...
flask test-db
if errorlevel 1 (
    echo.
    echo [ERROR] Could not connect to MySQL. Please fix .env and start MySQL, then re-run setup.bat.
    pause
    exit /b 1
)

echo [5/5] Applying Alembic migrations / initializing tables...
flask db upgrade
if errorlevel 1 (
    echo [INFO] Falling back to flask init-db...
    flask init-db
)

echo.
echo Setup complete! Next step: create your first Administrator account:
echo     call venv\Scripts\activate.bat
echo     flask create-admin
echo.
echo Optional demo data (clearly separated from real records):
echo     flask seed-demo
echo.
echo Then double-click run.bat to start the website at http://127.0.0.1:5000
echo.
pause
