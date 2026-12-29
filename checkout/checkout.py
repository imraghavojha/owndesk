"""Compare Git checkout worker counts in disposable linked worktrees."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse, itertools, json, os, re, resource, shutil, subprocess, tempfile, time

GIT = shutil.which("git")
ENV = dict(PATH=os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", LC_ALL="C")
ARMS = ("stock", "two", "auto")


def git(cwd, *args, env=ENV):
    return subprocess.check_output([GIT, *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL, timeout=150)


def add(repo, path, workers=(), *, populate=True):
    args=[GIT, *workers, "worktree", "add", "--quiet", "--detach"]
    if not populate:
        args.append("--no-checkout")
    args.extend([path, "HEAD"])
    # Match T3 Code's one retry only when a sibling is still writing commondir.
    for attempt in range(2):
        r=subprocess.run(args,cwd=repo,env=ENV,capture_output=True,stdin=subprocess.DEVNULL,timeout=150)
        if not r.returncode:
            return attempt
        if attempt or path.exists() or not re.fullmatch(
            rb"fatal: failed to read (?:[^\n]*/)?worktrees/[^/\n]+/commondir: [^\n]*\n?", r.stdout+r.stderr):
            raise RuntimeError(r.stderr.decode(errors="replace")[-500:])
        time.sleep(.05)


def cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def report(**obj):
    print(json.dumps(obj), flush=True)


def run(base, repo, pool, count, arm, trial, expected):
    workers = {"stock": [], "two": ["-c", "checkout.workers=2"], "auto": ["-c", "checkout.workers=0"]}[arm]
    paths = [base / f"work-{i}" for i in range(count)]

    def start(path):
        before = time.monotonic_ns()
        retries = add(repo, path, workers)
        after = time.monotonic_ns()
        assert git(path, "status", "--porcelain") == b""
        return dict(retries=retries, add_ms=round((after - before) / 1e6, 2),
                    status_ms=round((time.monotonic_ns() - after) / 1e6, 2))

    before = cpu()
    begin = time.monotonic_ns()
    results = list(pool.map(start, paths))
    duration = round((time.monotonic_ns() - begin) / 1e6, 2)
    cost = round((cpu() - before) * 1000, 2)
    for path in paths:
        assert git(path, "write-tree") == expected
        # Force Git to hash each actual file through a separate, empty index.
        fresh = dict(ENV, GIT_INDEX_FILE=str(base / "verify.index"))
        git(path, "add", "-f", "--", ".", env=fresh)
        assert git(path, "write-tree", env=fresh) == expected
        (base / "verify.index").unlink()
        probe = path / "check-independent.tmp"
        assert not probe.exists()
        probe.write_text(path.name)
        git(path, "add", "-f", "--", probe.name)
    for path in paths:
        assert git(path, "show", ":check-independent.tmp") == path.name.encode()
        git(repo, "worktree", "remove", "--force", path)
    report(arm=arm, trial=trial, agents=count, wall_ms=duration, cpu_ms=cost, times=results, verified=True)


def measure(source, base, args):
    repo = base / "fixture"
    git(base, "clone", "--quiet", "--bare", "--no-hardlinks", "--no-tags", source, repo)
    expected = git(repo, "rev-parse", "HEAD^{tree}")
    report(version=git(repo, "version").decode().strip(), source=expected.decode().strip(),
           files=git(repo, "ls-tree", "-rz", "--name-only", "HEAD").count(b"\0"),
           cpus=len(os.sched_getaffinity(0)), filesystem=subprocess.check_output(
               ["stat", "-fc", "%T", str(base)], text=True).strip())
    with ThreadPoolExecutor(max_workers=max(args.agents)) as pool:
        for trial, order in enumerate(itertools.islice(itertools.cycle(itertools.permutations(ARMS)), args.rounds)):
            for count in (args.agents if trial % 2 == 0 else reversed(args.agents)):
                for arm in order:
                    run(base, repo, pool, count, arm, trial, expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--agents", type=int, nargs="+", choices=[1, 2, 4], default=[1, 2, 4])
    parser.add_argument("--rounds", type=int, default=6)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        measure(args.source.resolve(), Path(directory), args)
