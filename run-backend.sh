#!/usr/bin/env bash
# ===== JEE AI Prep — Backend (Mac/Linux) =====
cd "$(dirname "$0")/backend"

command -v python3 >/dev/null || { echo "[ERROR] Python3 install karo: https://python.org"; exit 1; }

if [ ! -d .venv ]; then
  echo "[1/3] Virtual environment bana rahe hain..."
  python3 -m venv .venv
fi
source .venv/bin/activate

echo "[2/3] Dependencies install ho rahi hain..."
pip install -q -r requirements.txt

echo "[3/3] Backend: http://localhost:8000  (is terminal ko chalta rehne do)"
uvicorn app.main:app --host 0.0.0.0 --port 8000
