#!/usr/bin/env bash
# Run as the disposable account after installing the Openbox candidate.
set -euo pipefail
cd "$HOME"
[[ $EUID != 0 && -f .paired-disposable && -f replay.py ]]
common=$HOME/.local/lib/owndesk/current/lib/common.sh
override=$XDG_RUNTIME_DIR/systemd/user/agent-desktop@.service.d/90-paired.conf
mkdir -p -- "${override%/*}"
(set -C; : > "$override")
backup=$(mktemp)
cp -p -- "$common" "$backup"
cleanup() {
    cp -p -- "$backup" "$common"
    rm -- "$backup" "$override"
    systemctl --user daemon-reload
}
trap cleanup EXIT
printf '[Service]\nEnvironment=OWNDESK_SESSION=openbox\n' > "$override"
sed -i 's/^width=1280$/width=1440/;s/^height=800$/height=900/' "$common"
grep -qx width=1440 "$common" && grep -qx height=900 "$common" || exit 1
systemctl --user daemon-reload
systemd-run --user --scope --quiet python3 replay.py --batches "${1:-6}"
