#!/bin/bash
set -eu
export FLYOVER_START_DIR="$PWD"
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3.12 -m venv .venv
fi
if ! cmp -s requirements.txt .venv/installed.txt; then
  .venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
  cp requirements.txt .venv/installed.txt
fi
exec .venv/bin/python -I src/main.py "$@"
