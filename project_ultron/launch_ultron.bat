@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [PROJECT ULTRON] Creating Python virtual environment...
    py -3.13 -m venv .venv 2>nul || py -3.12 -m venv .venv 2>nul || python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Python 3.12+ was not found. Please install Python 3.12+ and retry.
        pause
        exit /b 1
    )
    echo [PROJECT ULTRON] Installing required packages...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
)

echo [PROJECT ULTRON] Launching interface...
".venv\Scripts\python.exe" main.py
if errorlevel 1 (
    echo [PROJECT ULTRON] Exited with error code %errorlevel%.
    pause
)
