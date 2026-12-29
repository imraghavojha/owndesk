#!/usr/bin/env bash
# Print user data for a fresh Ubuntu cloud instance. No changes to this host.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."

install_packages() {
    cat <<'SH'
export DEBIAN_FRONTEND=noninteractive
apt-get -o APT::Keep-Downloaded-Packages=false install -y --no-install-recommends \
  bubblewrap build-essential curl file git jq python-is-python3 \
  python3-bs4 python3-pil python3-requests python3-venv ripgrep sqlite3 time tmux unzip
SH
}

# Optional build step for a reusable VM image. Each clone still gets the
# normal cloud-init profile and checks for updated packages on first boot.
if [[ ${1:-} == --preinstall ]]; then
    cat <<'SH'
#!/bin/sh
set -eu
if [ -e /var/lib/cloud/instance ] || [ -s /var/lib/systemd/random-seed ] ||
    [ -n "$(find /etc/ssh /home /root -name 'ssh_host_*' -o -name authorized_keys)" ]; then
    echo "Use a fresh, never booted Ubuntu cloud image." >&2
    exit 1
fi
apt-get -o APT::Update::Error-Mode=any -o Acquire::IndexTargets::deb::Packages::KeepCompressed=true update
SH
    install_packages
    exit
fi

cat <<'YAML'
#cloud-config
package_update: true
runcmd:
  - |
    set -eu
    sysctl -p /etc/sysctl.d/90-owndesk.conf
YAML
install_packages | sed 's/^/    /'
cat <<'YAML'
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

for tool in bin/agent-capacity bin/agent-check bin/owndesk bin/owndesk-job; do
    write_file "/usr/local/$tool" 0755 < "$tool"
done
write_file /usr/local/share/owndesk/LICENSE 0644 < LICENSE
sed '/^# Private desktop/,$d' AGENTS.md | write_file /usr/local/share/owndesk/shell.md 0644
