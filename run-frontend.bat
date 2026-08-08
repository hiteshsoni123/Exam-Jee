@echo off
REM ===== JEE AI Prep — Frontend (Windows) =====
cd /d "%~dp0frontend"

where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js nahi mila! https://nodejs.org se LTS version install karo
  pause & exit /b 1
)

if not exist node_modules (
  echo [1/2] npm packages install ho rahe hain (pehli baar 2-3 min)...
  call npm install --no-audit --no-fund
)

echo [2/2] Website start ho rahi hai: http://localhost:3000
echo (Backend wali window bhi chalti rehni chahiye!)
call npm run dev
pause
