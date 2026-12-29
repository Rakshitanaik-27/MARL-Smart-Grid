@echo off
REM Optional: retrain both MARL agents and refresh results (about 45-60 minutes). Not needed for the demo.
cd /d "%~dp0"
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
python -m training.train_all
pause
