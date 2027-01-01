@echo off
rem Creates a private Python environment in this folder. Nothing is installed elsewhere.
cd /d "%~dp0"
set "PY="
for %%v in (3.14 3.12) do if not defined PY (py -%%v --version >nul 2>&1 && set "PY=-%%v")
if not defined PY (
    echo Python 3.14 was not found.
    echo Get it from https://www.python.org/downloads/windows/ and run this file again.
    pause
    exit /b 1
)
if not exist ".venv\Scripts\python.exe" py %PY% -m venv .venv
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --require-hashes -r requirements.txt
if errorlevel 1 (
    echo.
    echo The installation did not finish. Check your internet connection and that Python is 64-bit, then run this file again.
    pause
    exit /b 1
)
type nul > ".venv\installed"
echo.
echo Done. Start the app with start.bat
if not "%~1"=="quiet" pause
