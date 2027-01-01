@echo off
cd /d "%~dp0"
if not exist ".venv\installed" call .\install.bat quiet
if not exist ".venv\installed" exit /b 1
start "" ".venv\Scripts\pythonw.exe" -m ledger %*
