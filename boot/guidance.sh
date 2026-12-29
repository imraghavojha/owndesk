#!/usr/bin/env bash
# Exercise plain, system and managed configuration in a throwaway guest only.
set -euo pipefail
[[ $(hostname) == code-test && ! -e /etc/codex/config.toml && ! -e /etc/codex/managed_config.toml ]]
systemd-detect-virt --vm --quiet
guide=/usr/local/share/owndesk/shell.md
manifest=runner/AGENTS.md
echo "49b251253a652c74d39d992d25d777449da2b5e9dd1e6128e776e0dd1873bc5f  $guide" | sha256sum -c -
echo "be39ec81b470e40b46214b04bf5043b0be1001dc17f698bca5b8640b0fc2f204  $manifest" | sha256sum -c -
probe() {
    python3 -B runner/guidance.py "$guide" "$manifest" "$1" | tee -a guidance.jsonl
}

: > guidance.jsonl
probe plain
sudo install -d -m 0755 /etc/codex
python3 -c 'import json,sys;print("developer_instructions = "+json.dumps(open(sys.argv[1]).read()))' "$guide" |
    sudo tee /etc/codex/config.toml >/dev/null
probe system
sudo rm /etc/codex/config.toml

# Match the active keys written by v0.0.8's t3os-desktop-setup.
sudo install -D -m 0644 runner/agent-shell.sh /usr/local/lib/t3os/agent-shell.sh
{
    python3 -c 'import json,sys;print("developer_instructions = "+json.dumps(open(sys.argv[1]).read()))' "$manifest"
    cat <<'CONFIG'
[features]
shell_snapshot = false

[shell_environment_policy.set]
BASH_ENV = "/usr/local/lib/t3os/agent-shell.sh"
T3OS_AGENT = "codex"
CONFIG
} | sudo tee /etc/codex/managed_config.toml >/dev/null
probe managed
jq -es 'length==45 and all(.project==1) and
    all(.[] | select(.layer=="plain" and .setup=="link");.guide==1 and .reference==0) and
    all(.[] | select(.layer=="plain" and .setup=="existing");.existing==1 and .guide==0) and
    all(.[] | select(.layer=="plain" and .setup=="override");.override==1 and .guide==0)' guidance.jsonl
echo guidance_verified
