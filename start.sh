#!/usr/bin/env bash
# Sets everything up and opens the app at http://localhost:8000
set -e
cd "$(dirname "$0")"
command -v ffmpeg >/dev/null || { echo "ffmpeg is needed. On a Mac: brew install ffmpeg"; exit 1; }
[ -f .env ] || { cp .env.example .env; echo "Created .env. Add your Sarvam key there; until then the app runs in practice mode."; }
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
echo "Open http://localhost:8000"
exec .venv/bin/uvicorn app.main:app --port 8000
