@echo off
setlocal
cd /d "%~dp0"
if not exist "venv\Scripts\python.exe" (
    echo Open Run.bat first to set up Python.
    pause
    exit /b 1
)
"venv\Scripts\python.exe" -m unittest discover -v
pause
