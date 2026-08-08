#!/usr/bin/env bash
# ===== JEE AI Prep — Frontend (Mac/Linux) =====
cd "$(dirname "$0")/frontend"

command -v node >/dev/null || { echo "[ERROR] Node.js install karo: https://nodejs.org"; exit 1; }

if [ ! -d node_modules ]; then
  echo "[1/2] npm packages install ho rahe hain..."
  npm install --no-audit --no-fund
fi

echo "[2/2] Website: http://localhost:3000  (backend bhi chalta hona chahiye)"
npm run dev
