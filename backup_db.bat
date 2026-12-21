@echo off
setlocal EnableDelayedExpansion
title Delivery Ledger - MySQL Database Backup

echo ============================================================================
echo   Delivery Earnings and Payment Ledger - MySQL Backup Helper
echo ============================================================================
echo.

if not exist "backups" mkdir backups

set /p DB_HOST="MySQL Host [127.0.0.1]: "
if "%DB_HOST%"=="" set DB_HOST=127.0.0.1

set /p DB_PORT="MySQL Port [3306]: "
if "%DB_PORT%"=="" set DB_PORT=3306

set /p DB_NAME="Database Name [delivery_ledger_db]: "
if "%DB_NAME%"=="" set DB_NAME=delivery_ledger_db

set /p DB_USER="MySQL Username [root]: "
if "%DB_USER%"=="" set DB_USER=root

set "MYSQLDUMP_BIN=mysqldump"
where mysqldump >nul 2>nul
if errorlevel 1 (
    if exist "C:\xampp\mysql\bin\mysqldump.exe" (
        set "MYSQLDUMP_BIN=C:\xampp\mysql\bin\mysqldump.exe"
    ) else (
        echo [ERROR] mysqldump not found in PATH or C:\xampp\mysql\bin\.
        echo Add your MySQL bin folder to PATH ^(e.g. C:\Program Files\MySQL\MySQL Server 8.0\bin^).
        pause
        exit /b 1
    )
)

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set STAMP=%%i
set "OUTFILE=backups\%DB_NAME%_%STAMP%.sql"

echo.
echo Creating backup: %OUTFILE%
echo You will be prompted for your MySQL password ^(press Enter if blank in XAMPP^).
"%MYSQLDUMP_BIN%" --host=%DB_HOST% --port=%DB_PORT% --user=%DB_USER% --password --single-transaction --routines --triggers %DB_NAME% > "%OUTFILE%"

if errorlevel 1 (
    echo [ERROR] Backup failed. Check credentials and confirm MySQL is running.
    if exist "%OUTFILE%" del "%OUTFILE%"
    pause
    exit /b 1
)

echo.
echo [SUCCESS] Backup saved safely to: %OUTFILE%
pause
