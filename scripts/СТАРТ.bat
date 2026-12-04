@echo off
setlocal
title ДокПоток IRIS - Запуск

rem ============================================================
rem  ДокПоток IRIS - полный запуск одним файлом:
rem  1. PostgreSQL (служба Windows)  2. Миграции БД
rem  3. Backend (порт 8000)          4. Frontend (порт 5173)
rem  5. Открытие браузера
rem
rem  Сервисы стартуют через самовызов этого же файла
rem  с параметром backend/frontend - так надёжнее кавычек.
rem ============================================================

set "ROOT=%~dp0.."
pushd "%ROOT%"
set "ROOT=%CD%"
set "BACKEND=%ROOT%\project-root\backend"
set "FRONTEND=%ROOT%\project-root\frontend"
set "PY=%BACKEND%\.venv\Scripts\python.exe"

rem ---------- Дочерние окна сервисов ----------
if /i "%~1"=="backend" goto run_backend
if /i "%~1"=="frontend" goto run_frontend

echo ============================================
echo   ДокПоток IRIS - полный запуск
echo ============================================
echo.

rem ---------- Проверка окружения ----------
if not exist "%PY%" (
    echo [ОШИБКА] Не найден Python окружения backend:
    echo          %PY%
    echo          Создайте venv: cd project-root\backend ^& python -m venv .venv
    popd & pause & exit /b 1
)
if not exist "%FRONTEND%\node_modules" (
    echo [ОШИБКА] Не установлены зависимости frontend.
    echo          Выполните: cd project-root\frontend ^& npm install
    popd & pause & exit /b 1
)

rem ---------- 1. База данных PostgreSQL ----------
echo [1/4] Проверка базы данных PostgreSQL...
netstat -ano | findstr /r /c:":5432 .*LISTENING" >nul
if errorlevel 1 goto db_start
echo      PostgreSQL уже запущен (порт 5432).
goto db_done

:db_start
echo      PostgreSQL не запущен - требуются права администратора.
net session >nul 2>&1
if %errorlevel% neq 0 goto db_elevate
goto db_service

:db_elevate
echo      Перезапуск скрипта с правами администратора...
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
popd
exit /b

:db_service
echo      Запуск службы PostgreSQL...
net start postgresql-x64-16 >nul 2>&1
if errorlevel 1 net start PostgreSQL >nul 2>&1
timeout /t 3 >nul
netstat -ano | findstr /r /c:":5432 .*LISTENING" >nul
if errorlevel 1 (
    timeout /t 5 >nul
    netstat -ano | findstr /r /c:":5432 .*LISTENING" >nul
)
if errorlevel 1 goto db_fail
echo      PostgreSQL запущен.
goto db_done

:db_fail
echo [ОШИБКА] PostgreSQL не поднялся. Запустите службу вручную:
echo          services.msc -^> PostgreSQL
popd & pause & exit /b 1

:db_done

rem ---------- 2. Миграции базы данных ----------
echo [2/4] Применение миграций (alembic upgrade head)...
pushd "%BACKEND%"
"%PY%" -m alembic upgrade head
if errorlevel 1 (
    echo      [ПРЕДУПРЕЖДЕНИЕ] Миграции не применились - запуск продолжается.
)
popd

rem ---------- 3. Backend ----------
echo [3/4] Backend (порт 8000)...
netstat -ano | findstr /r /c:":8000 .*LISTENING" >nul
if errorlevel 1 (
    start "IRIS Backend" cmd /k ""%~f0" backend"
    echo      Backend запускается...
) else (
    echo      Backend уже запущен.
)

rem ---------- 4. Frontend ----------
echo [4/4] Frontend (порт 5173)...
netstat -ano | findstr /r /c:":5173 .*LISTENING" >nul
if errorlevel 1 (
    start "IRIS Frontend" cmd /k ""%~f0" frontend"
    echo      Frontend запускается...
) else (
    echo      Frontend уже запущен.
)

rem ---------- 5. Ожидание сервисов и открытие браузера ----------
echo.
echo Ожидание backend и frontend (до 60 сек)...
set /a N=0
:wait_ports
set "OK=1"
netstat -ano | findstr /r /c:":8000 .*LISTENING" >nul || set "OK=0"
netstat -ano | findstr /r /c:":5173 .*LISTENING" >nul || set "OK=0"
if "%OK%"=="1" goto ports_ready
set /a N+=1
if %N% geq 60 goto ports_timeout
timeout /t 1 >nul
goto wait_ports

:ports_timeout
echo [ПРЕДУПРЕЖДЕНИЕ] Не все сервисы поднялись за 60 секунд.
echo                  Проверьте окна IRIS Backend / IRIS Frontend.

:ports_ready
echo.
echo ============================================
echo   ДокПоток IRIS: http://localhost:5173
echo.
echo   Окна "IRIS Backend" и "IRIS Frontend" держат
echo   серверы запущенными. Закрытие окна = остановка.
echo ============================================
start "" "http://localhost:5173"
popd
endlocal
exit /b 0

rem ============================================================
rem  Дочерние окна (вызываются из start выше)
rem ============================================================
:run_backend
title IRIS Backend
cd /d "%BACKEND%"
"%PY%" -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
exit /b

:run_frontend
title IRIS Frontend
cd /d "%FRONTEND%"
call npm run dev
exit /b
