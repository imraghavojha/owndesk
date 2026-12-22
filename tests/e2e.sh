#!/usr/bin/env bash
set -euo pipefail
release=$(realpath -e -- "${1:?Usage: tests/e2e.sh INSTALLED_RELEASE}")
tests=$(dirname -- "$0")
# Check before the first desktop can seed from an existing login. Only run on a disposable user.
digest=$(printf %s owndesk-login | sha256sum)
for dir in "$HOME/.local/"{share,state}"/agent-desktop/${digest:0:12}"; do
    if [[ -e $dir || -L $dir ]]; then
        echo "Refusing to use an existing login. Use a fresh disposable account." >&2
        exit 1
    fi
done
"$tests/client.sh"
for check in e2e live everyday; do
    python3 "$tests/verify/check.py" "$release/mcp/.venv/bin/python" -B "$tests/$check.py" "$release"
done
