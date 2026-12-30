"""One ordinary SSH client per call. Use the private worker directory for its socket."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import time

assert os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
assert Path("ssh.conf").is_file() and Path("key").is_file()
clock = time.perf_counter
opts = ["ssh", "-F", "ssh.conf", "-oBatchMode=yes", "-oConnectTimeout=8", "-oLogLevel=ERROR"]
shared = ["-oControlMaster=auto", "-oControlPersist=60", "-oControlPath=control"]
direct = ["-S", "none"]
if os.getenv("EXPERIMENT") == "sshvm":
    shared = []
    config = sp.check_output([*opts, "-G", "worker"], text=True).splitlines()
    assert "controlmaster auto" in config and "controlpersist 60" in config
    socket_path = Path(next(x.split()[1] for x in config if x.startswith("controlpath ")))
    assert socket_path.name.startswith("control-")
else:
    socket_path = Path("control")
suite = "python3 -B -m unittest discover -s tests -p test_doctor.py"
files = "bin/t3os-doctor tests/test_doctor.py"

def ssh(flags, cmd, data=None):
    return sp.check_output([*opts, *flags, "worker", "set -eu; " + cmd], input=data, timeout=60, stderr=sp.PIPE)

def job(i, flags):
    directory = f"/work/job-{i}"
    times = []

    def call(cmd, data=None, cwd=directory):
        start = clock()
        answer = ssh(flags, "cd " + cwd + "; " + cmd, data)
        times.append(round((clock()-start)*1000, 2))
        return answer

    assert not call(f"owndesk --worktree {directory} bin tests && cd {directory} && git status --porcelain", cwd="/work/base")
    hits = call(f"rg -lF 'lid close ignored' {files}").decode().splitlines()
    assert sorted(hits) == files.split()
    assert b"def boot_lid(" in call("rg -n -A22 '^def boot_lid' bin/t3os-doctor")
    replace = f"sed -i 's/lid close ignored/lid action ignored {i}/'"
    call(f"{replace} tests/test_doctor.py; if {suite} >red 2>&1; then exit 1; fi; grep -Fq 'FAILED (failures=1)' red; rm red")
    call(f"{replace} bin/t3os-doctor")
    patch = call(f"agent-check --scope bin --scope tests --files {files} -- 'git diff --cached --check' '{suite}'")
    assert f"lid action ignored {i}".encode() in patch
    assert call(f"git diff --binary -- {files}") == patch
    # Exercise both directions of the SSH stream. Apply exactly the output under test.
    call("git apply --check -", patch, cwd="/work/base")
    return dict(ms=times, digest=hashlib.sha256(patch).hexdigest(), size=len(patch))

def control(cmd):
    sp.run([*opts, *shared, "-O", cmd, "worker"], timeout=10, stderr=sp.PIPE, check=True)

def main():
    expected = {}
    for trial in range(4):
        for n in ([1, 4] if trial % 2 == 0 else [4, 1]):
            for use in ([False, True] if trial in (0, 3) else [True, False]):
                assert not socket_path.exists()
                flags = shared if use else direct
                with ThreadPoolExecutor(n) as pool:
                    begin = clock()
                    results = list(pool.map(lambda i: job(i, flags), range(n)))
                    wall = round((clock()-begin)*1000, 2)
                assert len({r["digest"] for r in results}) == n
                for i, row in enumerate(results):
                    assert len(row["ms"]) == 8 and expected.setdefault(i, row["digest"]) == row["digest"]
                if use:
                    control("check")
                    control("exit")
                # New connection after closing the master. Only remove our disposable workers.
                ssh(direct, "cd /work/base; " + "; ".join(f"git worktree remove --force /work/job-{i}" for i in range(n)))
                print(json.dumps(dict(trial=trial, agents=n, reuse=use, wall_ms=wall, jobs=results)), flush=True)

if __name__ == "__main__":
    main()
