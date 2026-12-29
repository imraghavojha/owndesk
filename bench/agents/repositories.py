#!/usr/bin/env python3
"""Exercise Git's native caches on identical disposable clones. Never configure the source."""
from contextlib import contextmanager
import itertools
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import time

GIT = shutil.which("git")
ARMS = ("stock", "monitor", "combined")
ACTIONS = {
    "status": ("status", "--short"),
    "diff": ("diff", "--stat"),
    "read": ("--no-optional-locks", "status", "--porcelain=v2", "--branch"),
}


def report(**values):
    print(json.dumps(values), flush=True)


def git(repo, *args):
    return subprocess.check_output([GIT, *args], cwd=repo, timeout=120, stdin=subprocess.DEVNULL)


def cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


@contextmanager
def monitor(path):
    start = time.monotonic()
    cmd = [GIT, "fsmonitor--daemon"]
    daemon = subprocess.Popen([*cmd, "run"], cwd=path, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL)
    try:
        while subprocess.run([*cmd, "status"], cwd=path, capture_output=True, timeout=10).returncode:
            if daemon.poll() is not None or time.monotonic() - start > 10:
                raise RuntimeError("Linux Git with built-in fsmonitor support required")
            time.sleep(.002)
        report(arm=path.name, ready_ms=round(1000 * (time.monotonic() - start), 2))
        yield
        proc = Path("/proc") / str(daemon.pid)
        watches = sum(f.read_text().count("inotify wd:") for f in (proc / "fdinfo").iterdir())
        pss = next(line.split()[1] for line in (proc / "smaps_rollup").read_text().splitlines()
                   if line.startswith("Pss:"))
        report(arm=path.name, watches=watches, pss_kib=int(pss))
    finally:
        if daemon.poll() is None:
            subprocess.run([*cmd, "stop"], cwd=path, timeout=10, check=True)
            _, code, usage = os.wait4(daemon.pid, 0)
            daemon.returncode = os.waitstatus_to_exitcode(code)
            report(arm=path.name, daemon_cpu_ms=round(1000 * (usage.ru_utime + usage.ru_stime), 2))
        if daemon.returncode:
            raise RuntimeError("monitor stopped unexpectedly")


def measure(source, root, rounds):
    # Ignore host configuration and hooks. Use only the checked-out paths as data.
    os.environ.clear()
    os.environ.update(HOME=str(root), PATH=str(Path(GIT).parent) + ":/usr/bin:/bin",
                      GIT_CONFIG_NOSYSTEM="1", LC_ALL="C")
    repos = {key: root / key for key in ARMS}
    for key, repo in repos.items():
        git(root, "clone", "-q", "--shared", "--no-checkout", "--", str(source), str(repo))
        git(repo, "checkout", "-q", "--detach", "HEAD")
        if key != "stock":
            git(repo, "config", "--local", "core.untrackedCache", "true" if key == "combined" else "false")
    tracked = git(repos["stock"], "ls-files", "--stage", "-z").split(b"\0")
    paths = [os.fsdecode(v.split(b"\t", 1)[1]) for v in tracked if v.startswith(b"100644 ")]
    report(sha=git(repos["stock"], "rev-parse", "HEAD").decode().strip(), files=len(tracked) - 1,
           git=git(root, "--version").decode().strip(), rounds=rounds)
    orders = tuple(itertools.permutations(ARMS))
    with monitor(repos["monitor"]), monitor(repos["combined"]):
        for key in ("monitor", "combined"):
            git(repos[key], "config", "--local", "core.fsmonitor", "true")
        for i in range(rounds):
            rel = paths[(i + 1) * len(paths) // (rounds + 1)]
            original = (repos["stock"] / rel).read_bytes()
            new = Path(f"work-{i}/nested/note.txt")
            for step, phase in enumerate(["clean", "edit", "rename", "repeat", "restore"]):
                for repo in repos.values():
                    path = repo / rel
                    if phase == "edit":
                        path.write_bytes(original + b"\nupdated\n")
                        (repo / new).parent.mkdir(parents=True)
                        (repo / new).write_text("untracked\n")
                    if phase == "rename":
                        path.rename(path.with_name(path.name + ".moved"))
                    if phase == "restore":
                        path.with_name(path.name + ".moved").unlink()
                        path.write_bytes(original)
                        (repo / new).unlink()
                for action, args in ACTIONS.items():
                    outputs = {}
                    for arm in orders[(i + step) % len(orders)]:
                        start, cost = time.monotonic(), cpu()
                        outputs[arm] = git(repos[arm], *args)
                        elapsed = time.monotonic() - start
                        report(round=i, phase=phase, action=action, arm=arm, bytes=len(outputs[arm]),
                               ms=round(elapsed * 1000, 3), cpu_ms=round((cpu() - cost) * 1000, 3))
                    if len(set(outputs.values())) != 1:
                        wrong = [k for k, o in outputs.items() if o != outputs["stock"]]
                        raise RuntimeError(f"{wrong} output mismatch in {i} {phase} {args}")
                    if action == "status":
                        changed = phase not in ("clean", "restore")
                        if bool(outputs["stock"]) != changed or (changed and b"?? " not in outputs["stock"]):
                            raise RuntimeError(f"invalid worktree in {i} {phase}")
    report(verified=rounds * 5 * len(ACTIONS) * len(ARMS))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        measure(Path(sys.argv[1]).resolve(), Path(tmp), 18)
