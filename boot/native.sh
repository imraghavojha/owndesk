# shellcheck shell=bash disable=SC2016
set -euo pipefail
cd "$GITHUB_WORKSPACE"
# Run before any user-side tools or benchmark fixtures are copied.
box 'sudo python3 - "$HOME"' < boot/footprint.py | tee reports/footprint.jsonl
git -C candidate apply ../shared/replay.patch
tar -C candidate -cf - bench/agents/{replay,workloads}.py | box 'tar xf -'
box 'cat >trial.py' < shared/trial.py
box 'cat >native.py' < boot/native.py
box 'codex --version; python3 --version; uname -sr; git --version; nproc' | tee reports/host.txt
box 'systemd-run --user --scope --quiet --collect -- python3 -B native.py' | tee reports/native.jsonl
jq -se 'length == 32 and (map(.verified)|add)==960' reports/native.jsonl
