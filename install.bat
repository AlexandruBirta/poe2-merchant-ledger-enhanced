@echo off
rem Creates a private Python environment in this folder. Nothing is installed elsewhere.
cd /d "%~dp0"
py -3.12 --version >nul 2>&1
if errorlevel 1 (
    echo Python 3.12 was not found.
    echo Get it from https://www.python.org/downloads/windows/ and run this file again.
    pause
    exit /b 1
)
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --require-hashes -r requirements.txt
if errorlevel 1 (
    echo.
    echo The installation did not finish. Check your internet connection and run this file again.
    pause
    exit /b 1
)
type nul > ".venv\installed"
echo.
echo Done. Start the app with start.bat
if not "%~1"=="quiet" pause
