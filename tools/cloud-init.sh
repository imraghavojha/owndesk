#!/usr/bin/env bash
# Print user data for a fresh Ubuntu cloud instance. No changes to this host.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."

cat <<'YAML'
#cloud-config
package_update: true
runcmd:
  - |
    set -eu
    sysctl -p /etc/sysctl.d/90-owndesk.conf
    export DEBIAN_FRONTEND=noninteractive
    apt-get -o APT::Keep-Downloaded-Packages=false install -y --no-install-recommends \
      bubblewrap build-essential curl file git jq python-is-python3 \
      python3-bs4 python3-pil python3-requests python3-venv ripgrep sqlite3 time tmux unzip
    # Ubuntu 24.04 ships Bubblewrap's AppArmor profile separately.
    profile=/etc/apparmor.d/bwrap-userns-restrict
    if [ ! -e "$profile" ] && [ "$(cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null)" = 1 ]; then
        apt-get -o APT::Keep-Downloaded-Packages=false install -y --no-install-recommends apparmor-profiles
        install -m 0644 /usr/share/apparmor/extra-profiles/bwrap-userns-restrict "$profile"
        apparmor_parser -r "$profile"
    fi
write_files:
  - path: /etc/apt/apt.conf.d/90-owndesk
    content: |
      Acquire::IndexTargets::deb::Packages::KeepCompressed "true";
  - path: /etc/sysctl.d/90-owndesk.conf
    content: |
      fs.inotify.max_user_watches = 524288
      fs.inotify.max_user_instances = 1024
  - path: /etc/security/limits.d/90-owndesk.conf
    content: |
      * soft nofile 65536
      * hard nofile 1048576
  - path: /etc/systemd/user.conf.d/90-owndesk.conf
    content: |
      [Manager]
      DefaultLimitNOFILE=65536:1048576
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
