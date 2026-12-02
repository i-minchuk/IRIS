@echo off
rem Служебный скрипт: вызывается Планировщиком заданий Windows.
rem Без окна, без пауз. Лог - в backups\db\backup_task.log
set "PROJECT_ROOT=%~dp0.."
set "BACKEND_DIR=%PROJECT_ROOT%\project-root\backend"
set "VENV_PYTHON=%BACKEND_DIR%\.venv\Scripts\python.exe"
if not exist "%VENV_PYTHON%" exit /b 1
"%VENV_PYTHON%" "%BACKEND_DIR%\scripts\backup_db.py" backup >> "%PROJECT_ROOT%\backups\db\backup_task.log" 2>&1
