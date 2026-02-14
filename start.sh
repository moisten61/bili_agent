#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT"

BIND_PORT=8000

export PYTHONPATH="$PROJECT_ROOT:${PYTHONPATH:-}"

# Build frontend
echo "Building frontend..."
cd "$PROJECT_ROOT/web"
if command -v pnpm &> /dev/null; then
    pnpm install --frozen-lockfile && pnpm build
elif command -v npm &> /dev/null; then
    npm install && npm run build
else
    echo "Error: pnpm or npm not found"
    exit 1
fi
cd "$PROJECT_ROOT"
echo "Frontend build complete."

if [[ "${RELOAD:-false}" == "true" ]]; then
    exec uv run gunicorn main:app --bind 0.0.0.0:${BIND_PORT} --worker-class uvicorn.workers.UvicornWorker --reload
else
    exec uv run gunicorn main:app --bind 0.0.0.0:${BIND_PORT} --worker-class uvicorn.workers.UvicornWorker
fi
