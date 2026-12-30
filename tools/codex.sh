#!/bin/sh
# For ubuntu.sh --prepare only. Run inside the unbooted guest filesystem.
set -eu
if [ -e /var/lib/cloud/instance ] || [ -s /var/lib/systemd/random-seed ]; then
    echo "Use a fresh, never booted Ubuntu image." >&2
    exit 1
fi

umask 022
cd /tmp
curl -fsSL --retry 3 -o codex.tar.gz \
    https://releases.openai.com/codex/releases/0.180.0/codex-package-x86_64-unknown-linux-musl.tar.gz
echo '2cb8bcc392ab7d5a18e767bbd7350fbd88d499ada25d6ba7baaf33dc10b70cb2  codex.tar.gz' | sha256sum -c -
mkdir /opt/codex
tar -xzf codex.tar.gz -C /opt/codex --no-same-owner
rm codex.tar.gz
ln -s /opt/codex/bin/codex /usr/local/bin/codex
mkdir -p /etc/skel/.codex
ln -s /usr/local/share/owndesk/shell.md /etc/skel/.codex/AGENTS.md
