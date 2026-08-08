@echo off
REM ===== JEE AI Prep — Backend (Windows) =====
cd /d "%~dp0backend"

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python nahi mila! https://python.org/downloads se install karo
  echo         Install karte waqt "Add Python to PATH" checkbox zaroor tick karna.
  pause & exit /b 1
)

if not exist .venv (
  echo [1/3] Virtual environment bana rahe hain...
  python -m venv .venv
)

call .venv\Scripts\activate.bat

echo [2/3] Dependencies install ho rahi hain (pehli baar 1-2 min)...
pip install -q -r requirements.txt

echo [3/3] Backend start ho raha hai: http://localhost:8000
echo (Is window ko band mat karna!)
uvicorn app.main:app --host 0.0.0.0 --port 8000
pause
