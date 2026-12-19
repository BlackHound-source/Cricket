#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/mathsproach-3d"
VENV_DIR="$BACKEND_DIR/.venv"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is required. Install Python 3.11 or newer, then run this script again." >&2
  exit 1
fi
if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "Node.js 20 or newer (including npm) is required. Install it, then run this script again." >&2
  exit 1
fi

if [[ ! -x "$VENV_DIR/bin/uvicorn" ]]; then
  python3 -m venv "$VENV_DIR"
fi
if [[ ! -x "$VENV_DIR/bin/uvicorn" ]]; then
  "$VENV_DIR/bin/python" -m pip install -r "$BACKEND_DIR/requirements.txt"
fi
if [[ ! -x "$FRONTEND_DIR/node_modules/.bin/vite" ]]; then
  (cd "$FRONTEND_DIR" && npm install --cache "$ROOT_DIR/.npm-cache")
fi

cleanup() {
  if [[ -n "${FRONTEND_PID:-}" ]]; then kill "$FRONTEND_PID" 2>/dev/null || true; fi
  if [[ -n "${BACKEND_PID:-}" ]]; then kill "$BACKEND_PID" 2>/dev/null || true; fi
}
trap cleanup EXIT INT TERM

(cd "$BACKEND_DIR" && "$VENV_DIR/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000) &
BACKEND_PID=$!

echo "Starting API and loading the bundled cricket history..."
for _ in $(seq 1 600); do
  if curl --silent --fail http://127.0.0.1:8000/api/ready >/dev/null; then
    break
  fi
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "The API stopped during startup. Check the backend error above." >&2
    exit 1
  fi
  sleep 1
done
if ! curl --silent --fail http://127.0.0.1:8000/api/ready >/dev/null; then
  echo "The API did not become ready within 10 minutes. Check the backend output above." >&2
  exit 1
fi

(cd "$FRONTEND_DIR" && npm run dev -- --host 127.0.0.1) &
FRONTEND_PID=$!

echo ""
echo "Cricket Analyst is running at http://localhost:5173"
echo "API docs: http://localhost:8000/docs"
echo "Press Ctrl+C to stop both servers."
wait "$FRONTEND_PID"
