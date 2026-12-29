# shellcheck shell=bash disable=SC2016
set -euo pipefail
cd "$GITHUB_WORKSPACE"
git -C candidate apply ../shared/replay.patch
tar -C candidate -cf - bench/agents/{replay,workloads}.py | box 'tar xf -'
box 'cat >trial.py' < shared/trial.py
box 'cat >crossover.py' < boot/crossover.py
(
    cd t3os
    patch -p1 < ../boot/startup.patch
    python3 -B -m unittest discover -s tests -p test_agent_shell.py
    python3 -B -m unittest discover -s tests -p test_t3os.py
)
tar -C t3os/stick/root/usr/local -cf - bin/t3os lib/t3os/agent-shell.sh | box 'mkdir tuned && tar -C tuned -xf -'
box 'codex --version; python3 --version; uname -sr; git --version; nproc' | tee reports/host.txt
box 'systemd-run --user --scope --quiet --collect -- python3 -B crossover.py' | tee reports/crossover.jsonl
jq -se 'length == 144 and (map(.verified)|add)==4320' reports/crossover.jsonl
