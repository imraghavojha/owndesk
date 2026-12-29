# shellcheck shell=bash disable=SC2016
set -euo pipefail
# Sourced by the upstream VM test after the stock checks. Only a clean, disposable guest.
cd "$GITHUB_WORKSPACE"
box 'python3 - installed' < boot/inventory.py | tee reports/installed.jsonl
(cd focused && sha256sum bin/{agent-capacity,agent-check,owndesk-job}) | \
    sed 's|  bin/|  /usr/local/bin/|' | box 'sha256sum -c -'
box 'python3 -' <<'PY'
import json, tomllib
from pathlib import Path
guide=Path("/etc/t3os/AGENTS.md").read_text()
assert Path("/etc/claude-code/CLAUDE.md").read_text()==guide
cfg=tomllib.loads(Path("/etc/codex/managed_config.toml").read_text())
assert cfg["developer_instructions"]==guide and cfg["features"]["shell_snapshot"] is False
assert guide.count("t3os guide catches")==guide.count("owndesk-job --help")==1
assert json.loads(Path("/var/lib/t3os/history.jsonl").read_text().splitlines()[0])["modified"]
print("verified installed tools and managed instructions")
PY
tar -cf - source | box 'tar xf -'
box 'bash -s -- own' < boot/verify.sh | tee reports/verified.txt
sed 's/sudo -n loginctl enable-linger "\$USER"/loginctl show-user "$USER" -p Linger | grep -Fx Linger=yes/' boot/jobs.sh | \
    box 'bash -s -- start linger'
sleep 31
box 'bash -s -- check linger' < boot/jobs.sh | tee reports/jobs.txt
box 'python3 - final' < boot/inventory.py | tee reports/final.jsonl
# Ask the installed client for a first request, with no account or real provider.
box 'command -v codex && codex --version'
box 'cat > guidance.py' < boot/guidance.py
box 'python3 -' <<'PY' | tee reports/guidance.jsonl
import json, tempfile
from pathlib import Path
from guidance import inspect
manifest=Path("/etc/t3os/AGENTS.md")
for mode in ("normal","custom","ignored"):
    with tempfile.TemporaryDirectory() as tmp:
        result=inspect(Path(tmp),"stock",mode,None,manifest)
        print(json.dumps(result),flush=True)
        assert result["project"]==result["guide"]==result["reference"]==1
PY
echo "Integrated installer passed"
