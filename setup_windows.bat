@echo off
REM One-time setup for Windows 11: creates a virtual environment and installs packages.
cd /d "%~dp0"
echo [1/4] Checking Python...
python --version
if errorlevel 1 (
  echo Python was not found. Install Python 3.10-3.13 from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
echo [2/4] Creating virtual environment .venv ...
if not exist .venv\Scripts\python.exe python -m venv .venv
call .venv\Scripts\activate.bat
echo [3/4] Installing packages (needs internet, about 2-4 minutes)...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Package installation failed. Check your internet connection and run this file again.
  pause
  exit /b 1
)
echo [4/4] Running automated tests...
python -m pytest -q
echo.
echo Setup complete. Double-click run_project.bat to start the dashboard.
pause
