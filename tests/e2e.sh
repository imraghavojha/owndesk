#!/usr/bin/env bash
set -euo pipefail
release=$(realpath -e -- "${1:?Usage: tests/e2e.sh INSTALLED_RELEASE}")
tests=$(dirname -- "$0")
"$release/mcp/.venv/bin/python" -B "$tests/e2e.py" "$release"
"$release/mcp/.venv/bin/python" -B "$tests/live.py" "$release"
