@echo off
chcp 65001 >nul 2>&1
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    .venv\Scripts\python.exe -B -X utf8 scripts\check_progress.py --open
) else (
    python -B -X utf8 scripts\check_progress.py --open
)
if errorlevel 1 (
    echo Could not open the progress board. See details above.
    pause >nul
    exit /b 1
)
