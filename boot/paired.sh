# shellcheck shell=bash disable=SC2016
set -euo pipefail
cd "$GITHUB_WORKSPACE"
source boot/sizing.sh
tar -C candidate -cf - bench/agents/{replay,workloads}.py | box 'tar xf -'
box 'cat >trial.py' < shared/trial.py
box 'cat >native.py' < boot/native.py
box 'codex --version; python3 --version; uname -sr; git --version; nproc; lscpu | grep "Model name:"' | tee reports/host.txt
box 'systemd-run --user --scope --quiet --collect -- python3 -B native.py --warm' | tee reports/native.jsonl
jq -se 'length == 32 and (map(.verified)|add)==960' reports/native.jsonl
# Only public source and its shallow Git metadata, checked out without credentials.
tar -cf - code/.git checkout/checkout.py | box 'tar xf -'
box 'git -C code rev-parse HEAD' | grep -Fx 5a750d1a8cbf7911424c0d3515eadaba4a784d44
box 'TMPDIR="$HOME" python3 -B checkout/checkout.py code --agents 1 4 --rounds 2' | tee reports/checkout.jsonl
jq -se 'length==13 and .[0].files==41725 and all(.[1:][]; .verified)' reports/checkout.jsonl
