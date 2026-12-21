#!/usr/bin/env bash
set -euo pipefail

if [ ! -d "venv" ]; then
  echo "[ERROR] Virtual environment 'venv' not found."
  echo "Run: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

if [ ! -f ".env" ]; then
  echo "[ERROR] Missing '.env'. Copy '.env.example' to '.env' and configure DB_* settings."
  exit 1
fi

# shellcheck disable=SC1091
source venv/bin/activate
flask test-db
echo "Open http://127.0.0.1:5000 in your browser. Press CTRL+C to stop."
exec python run.py
