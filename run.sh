#!/usr/bin/env bash
# VideoForge -- start the local server on 127.0.0.1:7438
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  python3 -m venv .venv
  ./.venv/bin/pip install -q --upgrade pip
  ./.venv/bin/pip install -q -r requirements.txt
fi

export VIDEOFORGE_PORT="${VIDEOFORGE_PORT:-7438}"
exec ./.venv/bin/python server/app.py
