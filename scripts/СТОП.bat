@echo off
setlocal
title ДокПоток IRIS - Остановка

rem ============================================================
rem  ДокПоток IRIS - остановка:
rem  1. Backend (порт 8000)   2. Frontend (порт 5173)
rem  3. По желанию - PostgreSQL
rem ============================================================

echo ============================================
echo   ДокПоток IRIS - остановка
echo ============================================
echo.

rem ---------- Backend (порт 8000) ----------
echo [1/3] Остановка backend (порт 8000)...
set "FOUND=0"
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /r /c:":8000 .*LISTENING"') do (
    taskkill /PID %%p /T /F >nul 2>&1
    set "FOUND=1"
)
if "%FOUND%"=="1" (echo      Backend остановлен.) else echo      Backend не был запущен.

rem ---------- Frontend (порт 5173) ----------
echo [2/3] Остановка frontend (порт 5173)...
set "FOUND=0"
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /r /c:":5173 .*LISTENING"') do (
    taskkill /PID %%p /T /F >nul 2>&1
    set "FOUND=1"
)
if "%FOUND%"=="1" (echo      Frontend остановлен.) else echo      Frontend не был запущен.

rem ---------- PostgreSQL (по желанию) ----------
echo [3/3] PostgreSQL...
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo      Пропуск: остановка PostgreSQL требует прав администратора.
    goto done
)
choice /c YN /t 10 /d N /m "      Остановить службу PostgreSQL"
if errorlevel 2 goto done
echo      Остановка службы PostgreSQL...
net stop postgresql-x64-16 >nul 2>&1
if errorlevel 1 net stop PostgreSQL >nul 2>&1
if errorlevel 1 (echo      [ПРЕДУПРЕЖДЕНИЕ] Не удалось остановить PostgreSQL.) else echo      PostgreSQL остановлен.

:done
echo.
echo ============================================
echo   Остановка завершена.
echo ============================================
endlocal
