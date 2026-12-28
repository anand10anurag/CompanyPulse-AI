@echo off
setlocal
cd /d "%~dp0"
title CompanyPulse AI
echo CompanyPulse AI - local workspace
if not exist "venv\Scripts\python.exe" (
    echo Creating the project environment...
    py -3 -m venv venv
    if errorlevel 1 goto fail
)
if not exist "venv\.installed" (
    echo Installing dependencies. Internet access is needed for this step.
    "venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto fail
    echo installed>venv\.installed
)
echo Open http://127.0.0.1:8501 in your browser. Keep this window open.
"venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless false
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup or launch failed. Read the error above. See README.md for manual commands.
pause
exit /b 1
