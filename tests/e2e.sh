#!/usr/bin/env bash
set -euo pipefail
release=$(realpath -e -- "${1:?Usage: tests/e2e.sh INSTALLED_RELEASE}")
exec "$release/mcp/.venv/bin/python" -B "$(dirname -- "$0")/e2e.py" "$release"
