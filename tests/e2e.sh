#!/usr/bin/env bash
set -euo pipefail
release=$(realpath -e -- "${1:?Usage: tests/e2e.sh INSTALLED_RELEASE}")
export LD_LIBRARY_PATH="$release/d-pyautogui/.venv/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$release/d-pyautogui/.venv/bin/python" -B "$(dirname -- "$0")/e2e.py" "$release"
