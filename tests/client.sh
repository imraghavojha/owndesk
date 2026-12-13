#!/usr/bin/env bash
# Install just the independent test client, outside every release.
set -euo pipefail
cd -- "$(dirname -- "$0")"
if ! cmp -s client.txt .venv/client/pins; then
    mkdir -p .venv
    python3 -m pip --disable-pip-version-check install --target .venv/client --upgrade -r client.txt
    cp client.txt .venv/client/pins
fi
