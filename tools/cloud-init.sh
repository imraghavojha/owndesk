#!/usr/bin/env bash
# Print user data for a fresh Ubuntu cloud instance. No changes to this host.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."

cat <<'YAML'
#cloud-config
package_update: true
packages:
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
write_files:
YAML

write_file() {
    printf '  - path: %s\n    permissions: "%s"\n    content: |+\n' "$1" "$2"
    sed 's/^/      /'
}

for tool in bin/agent-capacity bin/agent-check bin/agent-work; do
    write_file "/usr/local/$tool" 0755 < "$tool"
done
write_file /usr/local/share/owndesk/LICENSE 0644 < LICENSE
sed '/^# Private desktop/,$d' AGENTS.md | write_file /usr/local/share/owndesk/shell.md 0644
