#!/usr/bin/env bash
# Print user data for a fresh Ubuntu cloud instance. No changes to this host.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."

cat <<'YAML'
#cloud-config
package_update: true
packages:
  - bubblewrap
  - build-essential
  - curl
  - git
  - jq
  - python-is-python3
  - python3-venv
  - ripgrep
  - sqlite3
  - time
  - tmux
  - unzip
# Ubuntu 24.04 ships Bubblewrap's AppArmor profile separately.
runcmd:
  - |
    set -eu
    profile=/etc/apparmor.d/bwrap-userns-restrict
    if [ ! -e "$profile" ] && [ "$(cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null)" = 1 ]; then
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends apparmor-profiles
        install -m 0644 /usr/share/apparmor/extra-profiles/bwrap-userns-restrict "$profile"
        apparmor_parser -r "$profile"
    fi
write_files:
YAML

write_file() {
    printf '  - path: %s\n    permissions: "%s"\n    content: |+\n' "$1" "$2"
    sed 's/^/      /'
}

for tool in bin/agent-capacity bin/agent-check bin/owndesk-job; do
    write_file "/usr/local/$tool" 0755 < "$tool"
done
write_file /usr/local/share/owndesk/LICENSE 0644 < LICENSE
sed '/^# Private desktop/,$d' AGENTS.md | write_file /usr/local/share/owndesk/shell.md 0644
