"""Collect one or several existing OwnDesk jobs, checking each outcome."""
import json
import os
from pathlib import Path
import random
import subprocess as sp
import sys
import tempfile
import time

old, new = (str(Path(f).resolve()) for f in sys.argv[1:])
seq = """
job=$1
shift
for name; do "$job" status "$name" || exit; done
"""
parallel = """
job=$1
shift
pids=()
for name; do
    "$job" status "$name" &
    pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid" || exit; done
"""
rng = random.Random(191)
prefix = "compare-" + str(os.getpid()) + "-"
commands = [
    ["bash", "-eo", "pipefail", "-c", "gzip -c input | gzip -dc | cmp - input"],
    ["python3", "-IB", "-c", "import sqlite3; assert sqlite3.connect(':memory:').execute('select 20 + 22').fetchone() == (42,)"],
    ["git", "diff", "--exit-code", "--", "input"],
    ["sha256sum", "-c", "checksum"],
]

def run(*cmd, **kwargs):
    return sp.check_output(cmd, text=True, timeout=30, **kwargs)

def measure(method, cmds, count, trial):
    start = time.monotonic_ns()
    out = run(*cmds)
    end = time.monotonic_ns()
    for prop in ["LoadState=loaded", "SubState=exited", "ExecMainStatus=0", "Result=success"]:
        assert out.splitlines().count(prop) == count
    if method == 'combined':
        assert sorted(s for s in out.splitlines() if s.startswith("Id=")) == [
            f"Id=owndesk-job-{name}.service" for name in names[:count]]
    print(json.dumps(dict(method=method, count=count, trial=trial,
                          wall_ms=round((end - start) / 1e6, 3))), flush=True)

with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    os.environ["XDG_STATE_HOME"] = d
    Path("input").write_bytes(os.urandom(1048576))
    Path("checksum").write_text(run("sha256sum", "input"))
    run("git", "init", "-q")
    run("git", "add", "input")
    names = []
    try:
        for i, argv in enumerate(commands):
            name = prefix + str(i)
            run(old, "start", name, "--", *argv)
            names.append(name)
        run(new, "status", *names, "--wait", "10")
        for trial in range(12):
            for count in ([1,4] if trial%2 else [4,1]):
                selected = names[:count]
                cases = {"single": [old,"status",*selected]} if count == 1 else {
                    "loop": ["bash","-c",seq,"bash",old,*selected],
                    "parallel": ["bash","-c",parallel,"bash",old,*selected]}
                cases["combined"] = [new,"status",*selected]
                order = list(cases)
                rng.shuffle(order)
                for mode in order:
                    measure(mode, cases[mode], count, trial)
    finally:
        for name in names:
            run(old,"clean",name)
