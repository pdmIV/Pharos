#!/bin/bash
# macOS (including its bundled Bash 3.2) and Linux local launcher.
set -euo pipefail

usage() {
  printf 'Usage: bash scripts/start.sh [PORT]\n\nStart Pharos on 127.0.0.1 (default port: 8000).\n'
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  usage
  exit 0
fi

if [[ $# -gt 1 ]]; then
  usage >&2
  exit 1
fi

PORT="${1:-8000}"
if [[ ! "$PORT" =~ ^[0-9]{1,5}$ ]]; then
  printf 'Error: PORT must be an integer between 1 and 65535.\n' >&2
  exit 1
fi
PORT=$((10#$PORT))
if (( PORT < 1 || PORT > 65535 )); then
  printf 'Error: PORT must be an integer between 1 and 65535.\n' >&2
  exit 1
fi

SCRIPT_DIR="$(cd -- "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
PYTHON="$PROJECT_ROOT/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
  printf 'Error: Create the macOS/Linux virtual environment and install dependencies first. See README.md.\n' >&2
  exit 1
fi
if [[ ! -f "$PROJECT_ROOT/frontend/dist/index.html" ]]; then
  printf 'Error: Build the frontend first: cd frontend && npm ci && npm run build\n' >&2
  exit 1
fi

cd -- "$PROJECT_ROOT"
"$PYTHON" "$SCRIPT_DIR/check_install.py" --port "$PORT"
printf 'Pharos: http://127.0.0.1:%s\n' "$PORT"
exec "$PYTHON" -m uvicorn app.main:app --app-dir "$PROJECT_ROOT/backend" --host 127.0.0.1 --port "$PORT"
