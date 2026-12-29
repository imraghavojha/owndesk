#!/usr/bin/env bash
# A login user in a fresh disposable guest. Never copy credentials into the VM.
set -euo pipefail
test "$(id -u)" != 0
cd "$HOME"
test ! -e .codex
printf 'before_client '; df -B1 --output=used / | tail -1
start=$SECONDS
CODEX_NON_INTERACTIVE=1 CODEX_RELEASE=0.180.0 sh runner/install.sh </dev/null
export PATH="$HOME/.local/bin:$PATH"
codex --version | grep -F '0.180.0'
printf 'client_install_s %d\n' "$((SECONDS-start))"
printf 'client_bytes '; du -sb .codex/packages | cut -f1
mkdir safe-space
cd safe-space
probe() {
    timeout 40 codex sandbox -c 'sandbox_mode="workspace-write"' -- /bin/bash -ec '
        echo test >inside
        grep -qx test inside
        if (echo outside > ../outside) 2>/dev/null; then exit 1; fi'
}
if probe; then
    echo "stock_sandbox pass"
else
    echo "stock_sandbox failed"
    test ! -e ../outside
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends bubblewrap
    probe
    echo "distro_sandbox pass"
fi
test ! -e ../outside
printf 'after_client '; df -B1 --output=used / | tail -1
# The replay provider's HTTP decoder uses zstd if a client compresses a request.
if ! command -v zstd; then
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends zstd
fi
cd "$HOME"
systemd-run --user --scope --quiet --collect -- python3 -B runner/client.py "$1" > sessions.jsonl
jq -es 'length==48 and ([.[].verified]|add)==1344' sessions.jsonl
echo client_verified
