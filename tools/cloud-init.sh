#!/usr/bin/env bash
# Print user data for a fresh Ubuntu cloud instance. No changes to this host.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."

install_packages() {
    cat <<'SH'
set -- bubblewrap build-essential curl file git jq python-is-python3 \
  python3-bs4 python3-pil python3-requests python3-venv ripgrep sqlite3 time tmux unzip
# Some Ubuntu images ship the Bubblewrap profile separately.
profile=/etc/apparmor.d/bwrap-userns-restrict
if [ ! -e "$profile" ]; then set -- "$@" apparmor-profiles; fi
if [ "$(dpkg-query -W -f='${db:Status-Status}\n' "$@" 2>/dev/null | grep -cx installed)" -ne "$#" ]; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get -o APT::Update::Error-Mode=any -o Acquire::IndexTargets::deb::Packages::KeepCompressed=true update
    apt-get -o APT::Keep-Downloaded-Packages=false install -y --no-install-recommends "$@"
fi
SH
}

# The builder and first boot use the same package list.
if [[ ${1:-} == --preinstall ]]; then
    cat <<'SH'
#!/bin/sh
set -eu
if [ -e /var/lib/cloud/instance ] || [ -s /var/lib/systemd/random-seed ] ||
    [ -n "$(find /etc/ssh /home /root -name 'ssh_host_*' -o -name authorized_keys)" ]; then
    echo "Use a fresh, never booted Ubuntu cloud image." >&2
    exit 1
fi
SH
    install_packages
    exit
fi

cat <<'YAML'
#cloud-config
runcmd:
  - |
    set -eu
    sysctl -p /etc/sysctl.d/90-owndesk.conf
YAML
install_packages | sed 's/^/    /'
# The private KVM worker accepts jobs that outlive its SSH session.
if [[ ${1:-} == --worker ]]; then echo '    loginctl enable-linger ubuntu'; fi
cat <<'YAML'
    if [ ! -e "$profile" ] && [ "$(cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null)" = 1 ]; then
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
