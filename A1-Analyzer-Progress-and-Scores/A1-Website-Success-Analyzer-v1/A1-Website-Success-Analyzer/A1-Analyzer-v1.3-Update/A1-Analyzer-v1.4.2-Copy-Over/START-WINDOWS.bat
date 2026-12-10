@echo off
cd /d "%~dp0"
where py >nul 2>&1 || (echo Install Python 3.11 or newer from python.org first. & pause & exit /b 1)
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (echo Dependency install failed. Check your internet connection. & pause & exit /b 1)
set "REPAIR_USERNAME=admin"
set /p "REPAIR_PASSWORD=Enter a unique test staff password (at least 16 characters): "
echo Public analyzer: http://127.0.0.1:8000/
echo Staff workspace: http://127.0.0.1:8000/repair
start "" http://127.0.0.1:8000/
.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
pause
