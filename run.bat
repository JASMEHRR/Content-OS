@echo off
rem Content OS launcher: setup-if-needed -> dashboard -> browser.
rem   run.bat            start the dashboard
rem   run.bat cli <engine> [...]   engine CLI passthrough
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [contentos] First run: creating virtual environment...
    py -3.12 -m venv .venv
    if errorlevel 1 (
        echo [contentos] ERROR: failed to create venv. Is Python 3.12 installed? & exit /b 1
    )
    echo [contentos] Installing dependencies...
    ".venv\Scripts\python.exe" -m pip install -e ".[dev]" --quiet
    if errorlevel 1 (
        echo [contentos] ERROR: dependency install failed. & exit /b 1
    )
)

if /i "%~1"=="cli" (
    ".venv\Scripts\python.exe" -m contentos %*
    exit /b %errorlevel%
)

start "" http://127.0.0.1:8317
".venv\Scripts\python.exe" -m contentos serve
