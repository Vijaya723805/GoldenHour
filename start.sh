#!/usr/bin/env bash
# Single-command launcher for GoldenHour (Backend FastAPI + Frontend Next.js)
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
PYTHON_BIN="$BACKEND_DIR/venv/bin/python"

if [ ! -x "$PYTHON_BIN" ]; then
  echo "Backend virtualenv not found at $PYTHON_BIN" >&2
  exit 1
fi

echo "[GoldenHour] Checking Supabase migration status..."
(cd "$BACKEND_DIR" && "$PYTHON_BIN" scripts/migrate_supabase.py status) || true

cleanup() {
  echo "[GoldenHour] Stopping backend and frontend..."
  kill "${BACKEND_PID:-}" "${FRONTEND_PID:-}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

(cd "$BACKEND_DIR" && "$PYTHON_BIN" -m uvicorn main:app --host 0.0.0.0 --port 8001 --reload --reload-dir app) &
BACKEND_PID=$!

(cd "$FRONTEND_DIR" && npm run dev -- -H 127.0.0.1) &
FRONTEND_PID=$!

echo "GoldenHour running:"
echo "  Frontend : http://127.0.0.1:3000"
echo "  Backend  : http://127.0.0.1:8001/api/v1/health"
wait
