@echo off
REM Starts the Smart Grid dashboard in your web browser (http://localhost:8501).
cd /d "%~dp0"
if exist .venv\Scripts\activate.bat (
  call .venv\Scripts\activate.bat
) else (
  echo Virtual environment not found - using system Python. Run setup_windows.bat first if packages are missing.
)
python -m streamlit run app.py
pause
