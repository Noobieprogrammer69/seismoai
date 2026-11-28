#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export NEXT_TELEMETRY_DISABLED=1
.venv/bin/python -m uvicorn seismoai.api:app --host 127.0.0.1 --port "${SEISMOAI_API_PORT:-8000}" &
api_pid=$!
cleanup() { kill "$api_pid" "${web_pid:-}" "${worker_pid:-}" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
npm run dev --prefix apps/web -- --port "${SEISMOAI_WEB_PORT:-3100}" &
web_pid=$!
.venv/bin/python -m seismoai.cli scheduler &
worker_pid=$!
wait -n "$api_pid" "$web_pid" "$worker_pid"
