# shellcheck shell=bash disable=SC2016
set -euo pipefail
cd "$GITHUB_WORKSPACE"
git -C candidate apply ../shared/replay.patch
tar -C candidate -cf - bench/agents/{replay,workloads}.py | box 'tar xf -'
box 'cat >trial.py' < shared/trial.py
box 'cat >resident.py' < boot/resident.py
box 'codex --version; /usr/bin/python3 --version; uname -sr; nproc; lscpu | grep "Model name:"; codex features list | grep -E "^mcp_(lazy_stdio_startup|connection_sharing) "' | tee reports/host.txt
if [[ $COMPARE == catalog ]]; then
    box 'systemd-run --user --scope --quiet --collect -- /usr/bin/python3 -B resident.py /usr/local/lib/t3os/desktop_mcp.py --projects' | tee reports/resident.jsonl
    jq -es 'length==25 and (map(.verified)|add)==1215 and all(.phases|length==4)' reports/resident.jsonl
else
    box 'systemd-run --user --scope --quiet --collect -- /usr/bin/python3 -B resident.py /usr/local/lib/t3os/desktop_mcp.py' | tee reports/resident.jsonl
    jq -es 'length==50 and (map(.verified)|add)==1300 and all(.phases|length==4)' reports/resident.jsonl
fi
