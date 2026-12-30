"""Run offline patch verification in an unprivileged image with no host mounts."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import subprocess as sp
import time

launch = ["docker", "run", "--network=none", "--cap-drop=ALL", "--security-opt=no-new-privileges"]
verify = r"""
    set -euo pipefail
    test ! -w /usr/local/bin
    git diff --quiet
    git diff --cached --quiet
    git apply --index
    if [[ ! -d build ]]; then mkdir build; (cd build && ../configure >/dev/null); fi
    agent-check -j 1 'git diff --cached --check' \
        "cd build && make -sj2 test test64 >results && test \"\$(grep -c 'test OK' results)\" = 3 && grep -aFq 'diagnostic $1' libz.a" >&2
    git diff --quiet
    git diff --cached --binary HEAD
"""

def patches(n, trial):
    changes = {}
    path = Path("source/zutil.c")
    orig = path.read_bytes()
    assert orig.count(b"insufficient memory") == 1
    try:
        for index in range(n):
            name = f"set{n}trial{trial}task{index}"
            path.write_bytes(orig.replace(b"insufficient memory", f"diagnostic {name}".encode()))
            changes[name] = sp.check_output(["git", "-C", "source", "diff", "--binary", "HEAD", "--", "zutil.c"])
            assert len(changes[name]) > 100
    finally:
        path.write_bytes(orig)
    return changes

def batch(mode, work, trial):
    def apply(name):
        if mode == "copy":
            launch_task = ["docker", "exec", "-i", "ready", "owndesk", "--copy", "/tmp/" + name]
        else:
            launch_task = [*launch, "--rm", "-i", "owndesk:" + mode]
        t = time.monotonic()
        patch = sp.check_output([*launch_task, "bash", "-c", verify, "--", name], input=work[name], timeout=90)
        if patch != work[name]:
            raise RuntimeError(f"Unexpected patch for {name}")
        return round(time.monotonic() - t, 4)

    t = time.monotonic()
    with ThreadPoolExecutor(len(work)) as pool:
        elapsed = list(pool.map(apply, work))
    wall = time.monotonic() - t
    if mode == "copy":
        sp.run(["docker", "exec", "ready", "rm", "-rf", "--", *("/tmp/" + key for key in work)], check=True)
    print(json.dumps(dict(trial=trial, mode=mode, n=len(work), total_s=round(wall, 4), times_s=elapsed,
                          patches=[hashlib.sha256(p).hexdigest() for p in work.values()])), flush=True)

def main():
    sp.run([*launch, "-d", "--name", "ready", "owndesk:prepared", "sleep", "1200"], check=True, stdout=sp.DEVNULL)
    try:
        orders = list(itertools.permutations(("plain", "copy", "prepared")))
        for trial in range(len(orders)):
            for n in ([1, 4] if trial%2 == 0 else [4, 1]):
                work = patches(n, trial)
                for mode in orders[(trial + (3 if n == 4 else 0)) % len(orders)]:
                    batch(mode, work, trial)
        sp.run(["docker", "exec", "ready", "git", "diff", "--exit-code", "HEAD"], check=True)
    finally:
        sp.run(["docker", "rm", "-f", "ready"], check=True, stdout=sp.DEVNULL)

if __name__ == "__main__":
    main()
