#!/usr/bin/env bash
# Sets up a virtual environment on first use, then starts the app on this machine only.
# ./run.sh --demo starts it with made-up data.
set -euo pipefail
cd "$(dirname "$0")"

if ! cmp -s requirements.txt .venv/installed.txt; then
  python3 -m venv .venv
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
  cp requirements.txt .venv/installed.txt
fi

exec .venv/bin/python -m local_agent_hub "$@"
