#!/usr/bin/env bash
# Sets up a virtual environment on first use, then starts the app on this machine only.
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8766}"
export SECRETS_DIR="${SECRETS_DIR:-$HOME/.secrets}"

if ! cmp -s requirements.txt .venv/installed.txt; then
  python3 -m venv .venv
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
  cp requirements.txt .venv/installed.txt
fi

echo "Open http://127.0.0.1:$PORT  (secrets: $SECRETS_DIR/secrets.md, stop: Ctrl+C)"
exec .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port "$PORT"
