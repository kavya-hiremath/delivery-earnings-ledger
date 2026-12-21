@echo off
setlocal EnableDelayedExpansion
title Delivery Ledger - MySQL Database Restore

echo ============================================================================
echo   Delivery Earnings and Payment Ledger - MySQL Restore Helper
echo   WARNING: Restoring overwrites existing tables in the target database!
echo ============================================================================
echo.

if not exist "backups" (
    echo [INFO] No "backups" folder found yet.
) else (
    echo Available SQL backup files in backups\:
    dir /b backups\*.sql
    echo.
)

set /p BACKUP_FILE="Enter full path to .sql backup file (e.g. backups\delivery_ledger_db_20261221_101500.sql): "
if not exist "%BACKUP_FILE%" (
    echo [ERROR] File not found: %BACKUP_FILE%
    pause
    exit /b 1
)

set /p DB_HOST="MySQL Host [127.0.0.1]: "
if "%DB_HOST%"=="" set DB_HOST=127.0.0.1

set /p DB_PORT="MySQL Port [3306]: "
if "%DB_PORT%"=="" set DB_PORT=3306

set /p DB_NAME="Target Database Name [delivery_ledger_db]: "
if "%DB_NAME%"=="" set DB_NAME=delivery_ledger_db

set /p DB_USER="MySQL Username [root]: "
if "%DB_USER%"=="" set DB_USER=root

set "MYSQL_BIN=mysql"
where mysql >nul 2>nul
if errorlevel 1 (
    if exist "C:\xampp\mysql\bin\mysql.exe" (
        set "MYSQL_BIN=C:\xampp\mysql\bin\mysql.exe"
    ) else (
        echo [ERROR] mysql client not found in PATH or C:\xampp\mysql\bin\.
        pause
        exit /b 1
    )
)

echo.
set /p CONFIRM="Type RESTORE to overwrite '%DB_NAME%' with '%BACKUP_FILE%': "
if not "%CONFIRM%"=="RESTORE" (
    echo Cancelled safely. No changes were made.
    pause
    exit /b 0
)

echo Creating database if missing...
"%MYSQL_BIN%" --host=%DB_HOST% --port=%DB_PORT% --user=%DB_USER% --password -e "CREATE DATABASE IF NOT EXISTS `%DB_NAME%` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
echo Restoring backup (enter MySQL password when prompted)...
"%MYSQL_BIN%" --host=%DB_HOST% --port=%DB_PORT% --user=%DB_USER% --password %DB_NAME% < "%BACKUP_FILE%"

if errorlevel 1 (
    echo [ERROR] Restore failed. Check SQL file, permissions, and MySQL status.
    pause
    exit /b 1
)

echo.
echo [SUCCESS] Database '%DB_NAME%' restored from %BACKUP_FILE%.
echo Verify integrity by running: flask reconcile
pause
