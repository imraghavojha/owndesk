#!/usr/bin/env bash
# Run standalone for the headless guest or source at the end of the stock T3 OS release test.
# shellcheck disable=SC2016
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted && ( $1 == own || $1 == release ) ]]
cd "$GITHUB_WORKSPACE"
target=$1
result=$PWD/reports/$target
mkdir -p "$result"
args=--warm
if [[ $target == own ]]; then
    args=--own
    guest=$(mktemp -d "$RUNNER_TEMP/own.XXXXXX")
    focused/tools/ubuntu.sh 26.04 "$guest/base"
    sha256sum "$guest/base/base.qcow2" | cut -c1-64 > "$result/image.txt"
    focused/tools/worker.sh "$guest/base/base.qcow2" "$guest/session" 22345
    sudo setfacl -m "u:$USER:rw" /dev/kvm
    CPUS=6 MEMORY=10G "$guest/session/start" &
    own_pid=$!
    trap 'kill "$own_pid" 2>/dev/null || true; wait "$own_pid" || true' EXIT
    box() ( cd "$guest/session"; ssh -F ssh.conf -o ConnectTimeout=4 -o BatchMode=yes -o LogLevel=ERROR worker "$@"; )
    limit=$((SECONDS+160))
    until box true 2>/dev/null; do
        kill -0 "$own_pid"
        (( SECONDS <= limit )) || exit 1
        sleep 1
    done
    box 'cloud-init status --wait && test -w /work && mountpoint -q /work && test -x /usr/local/bin/agent-check'
    box 'cat > install.sh && CODEX_NON_INTERACTIVE=1 CODEX_RELEASE=0.180.0 sh install.sh </dev/null' < runner/install.sh
    box 'rm install.sh'
else
    box 'test -f /etc/codex/managed_config.toml && test -s .cache/t3os/notice.json && ! command -v agent-check'
fi
box 'set -e; PATH="$HOME/.local/bin:$PATH"; codex --version; python3 --version; git --version; nproc; uname -sr; lscpu | grep "Model name:"' | tee "$result/host.txt"
grep -qx "codex-cli 0.180.0" "$result/host.txt"
box 'PATH="$HOME/.local/bin:$PATH" python3 - installed' < boot/inventory.py | tee "$result/installed.jsonl"
box 'sudo -n python3 -' <<'PY' | tee "$result/disk.jsonl"
from pathlib import Path
import json, os, shutil
os.sync()
parts = {}
for p in ["/", "/boot", "/boot/efi", "/home", "/var/lib/t3", "/work"]:
    if Path(p).is_mount():
        parts[p] = {"used":shutil.disk_usage(p).used, "device":os.stat(p).st_dev}
assert len(parts) == len({v["device"] for v in parts.values()})
print(json.dumps({"partitions":parts,"used":sum(v["used"] for v in parts.values())}))
PY
tar -C candidate -cf - bench/agents/{replay,workloads}.py | box 'tar xf -'
box 'cat >trial.py' < shared/trial.py
box 'cat >native.py' < boot/native.py
box "PATH=\"\$HOME/.local/bin:\$PATH\" systemd-run --user --scope --quiet --collect -- python3 -B native.py $args" | tee "$result/native.jsonl"
jq -se 'length == 32 and (map(.verified)|add)==960' "$result/native.jsonl"
tar -cf - code/.git boot/branches.py | box 'tar xf -'
box 'git -C code rev-parse HEAD' | grep -Fx 5a750d1a8cbf7911424c0d3515eadaba4a784d44
box 'git -C code checkout -qf --detach HEAD && git -C code config extensions.worktreeConfig true'
box "PATH=\"\$HOME/.local/bin:\$PATH\" python3 -Bu boot/branches.py duel $target" | tee "$result/branches.jsonl"
rows=8
if [[ $target == own ]]; then rows=12; fi
jq -se --argjson rows "$rows" 'length == $rows and (map(.n)|add)==($rows*2.5)' "$result/branches.jsonl"
