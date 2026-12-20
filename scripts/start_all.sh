#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
echo "Starting OutcomeIQ services from $ROOT_DIR..."

(cd "$ROOT_DIR/r-engine" && Rscript run_api.R) &
R_PID=$!

(cd "$ROOT_DIR/backend" && uvicorn app.main:app --host 0.0.0.0 --port 8000) &
API_PID=$!

(cd "$ROOT_DIR/frontend" && npm run dev -- --host 0.0.0.0 --port 5173) &
FE_PID=$!

trap 'kill $R_PID $API_PID $FE_PID 2>/dev/null || true' EXIT
echo "Frontend: http://localhost:5173 | Backend: http://localhost:8000/docs | R Engine: http://localhost:8001/health"
wait
