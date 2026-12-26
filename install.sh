#!/usr/bin/env bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")"
if [[ ! -x /usr/bin/python3 ]]; then
    echo 'Install the system Python 3 interpreter before running preflight.' >&2
    exit 1
fi
exec /usr/bin/python3 -IBS lib/install.py "$@"
