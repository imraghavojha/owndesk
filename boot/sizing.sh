# shellcheck shell=bash disable=SC2016
set -euo pipefail
cd "$GITHUB_WORKSPACE"
box 'test "$(hostname)" = t3os-vm && sudo -n sync && sudo -n fstrim -a'
du -B1 "${work:?}/disk.qcow2" | awk '{print "{\"qcow_bytes\":" $1 "}"}' | tee reports/backing.jsonl
box 'sudo python3 - "$HOME"' < boot/footprint.py | tee reports/footprint.jsonl
box 'python3 -B -' < boot/starts.py | tee reports/starts.jsonl
jq -se 'length == 121' reports/starts.jsonl
