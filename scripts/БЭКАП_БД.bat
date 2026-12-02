@echo off
chcp 65001 >nul
title DokPotok IRIS - Backup
color 0B

set "PROJECT_ROOT=%~dp0.."
set "BACKEND_DIR=%PROJECT_ROOT%\project-root\backend"
set "VENV_PYTHON=%BACKEND_DIR%\.venv\Scripts\python.exe"

if not exist "%VENV_PYTHON%" (
    echo ERROR: Python venv not found: %VENV_PYTHON%
    pause
    exit /b 1
)

echo ============================================
echo    DokPotok IRIS - Backup Database
echo ============================================
echo.

if /i "%~1"=="restore" goto restore

"%VENV_PYTHON%" "%BACKEND_DIR%\scripts\backup_db.py" list
echo.
"%VENV_PYTHON%" "%BACKEND_DIR%\scripts\backup_db.py" backup
echo.
echo Бэкапы хранятся в: %PROJECT_ROOT%\backups\db
echo Восстановление (БЭКАП_БД.bat restore) — только когда бэкенд ОСТАНОВЛЕН.
pause
exit /b 0

:restore
echo ВНИМАНИЕ: восстановление перезапишет текущую базу данных!
echo Остановите бэкенд (СТОП.bat) перед продолжением.
echo.
pause
"%VENV_PYTHON%" "%BACKEND_DIR%\scripts\backup_db.py" restore
pause
