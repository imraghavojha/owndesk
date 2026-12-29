"""Time repeat installs in linked worktrees with an existing pnpm content store."""
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, os, resource, subprocess, sys, tempfile, time
from pathlib import Path

STORE = Path(sys.argv[2]).resolve()
SUITE = sys.argv[3]
CHECKS = sys.argv[4]
assert CHECKS in ("concurrent", "serial")
if SUITE == "dependencies":
    PROJECTS = ["--filter", "@t3tools/monorepo", "--filter", "@t3tools/shared..."]
    ROOT = "packages/shared"
    MODULE = "effect"
    COMMAND = ["node_modules/.bin/vp", "test", "run", "--config", "../../vite.config.ts", "--dir", "."]
    TESTS = [f"src/{name}.test.ts" for name in
             ("diffExcerpt", "git", "markdownLinks", "orchestrationTiming", "projectMonogram")]
elif SUITE == "vue":
    PROJECTS = []
    ROOT = "."
    MODULE = "vitest"
    COMMAND = ["node_modules/.bin/vitest", "run", "--project=unit"]
    TESTS = [f"packages/reactivity/__tests__/{name}.spec.ts" for name in ("computed", "reactive", "ref")]
    TESTS += [f"packages/shared/__tests__/{name}.spec.ts" for name in ("normalizeProp", "escapeHtml")]
else:
    raise ValueError(SUITE)


def invoke(cwd, *args):
    p = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=240)
    if p.returncode != 0:
        print(p.stdout[-2400:].decode(errors="replace"), p.stderr[-2400:].decode(errors="replace"),
              file=sys.stderr)
        raise RuntimeError((str(args[0]), p.returncode))
    return p.stdout.decode()


def cpu():
    use = resource.getrusage(resource.RUSAGE_CHILDREN)
    return use.ru_stime + use.ru_utime


def size(*paths):
    return sum(int(row.split()[0]) for row in invoke(STORE, "du", "-s", "-B1", *paths).splitlines())


def install(path, mode):
    options = ["--config.virtual-store-type=global"] if mode == "global" else []
    invoke(path, "bash", "-c", 'pnpm "$@"', "bash", *options, *PROJECTS, "install", "--offline", "--frozen-lockfile",
           "--ignore-scripts", "--store-dir", STORE)
    module = (path / ROOT / "node_modules" / MODULE).resolve(strict=True)
    assert module.is_relative_to(STORE if mode == "global" else path), mode
    return module


def verify(path, workers=1, lock=None):
    root = path / ROOT
    result = path / "report.json"
    prefix = ["flock", lock] if lock is not None else []
    options = [f"--maxWorkers={workers}"] if workers else []
    try:
        invoke(root, *prefix, *COMMAND, *options, "--reporter=json", "--outputFile=" + str(result), *TESTS)
    except RuntimeError:
        if result.is_file():
            data = json.loads(result.read_text())
            for suite in data["testResults"]:
                if suite.get("message"):
                    print(Path(suite["name"]).name, suite["message"][:800], file=sys.stderr)
                for test in suite["assertionResults"]:
                    if test["status"] == "failed":
                        print(test["fullName"], str(test.get("failureMessages", []))[:1400], file=sys.stderr)
        raise
    data = json.loads(result.read_text())
    outcomes = sorted((Path(t["name"]).name, a["fullName"], a["status"])
                      for t in data["testResults"] for a in t["assertionResults"])
    assert data["success"] and len(outcomes) == data["numTotalTests"] and data["numPassedTests"] > 0
    assert {t[0] for t in outcomes} == {Path(f).name for f in TESTS}
    assert not invoke(path, "git", "diff", "--name-only")
    return data["numPassedTests"], hashlib.sha256(json.dumps(outcomes).encode()).hexdigest()


def measure(source, temp):
    repo = temp / "source"
    invoke(temp, "git", "clone", "-q", "--bare", "--no-hardlinks", source, repo)
    reference = None
    plan = [("default", 1, -1), ("global", 1, -1)]
    for trial, first in enumerate(("default", "global", "global", "default")):
        for n in ([1, 4] if trial % 2 == 0 else [4, 1]):
            for arm in (first, "global" if first == "default" else "default"):
                plan.append((arm, n, trial))
    with ThreadPoolExecutor(max_workers=4) as pool:
        for mode, count, trial in plan:
            print("Measuring", mode, count, trial, file=sys.stderr, flush=True)
            group = [temp / f"tree{i}" for i in range(count)]
            for path in group:
                invoke(repo, "git", "-c", "checkout.workers=0", "worktree", "add", "-q", "--detach", path, "HEAD")
            initial = size(STORE, *group)
            before = cpu()
            start = time.perf_counter()
            resolved = list(pool.map(install, group, [mode] * count))
            duration = time.perf_counter() - start
            cost = cpu() - before
            assert len(set(resolved)) == (1 if mode == "global" else count)
            added = size(STORE, *group) - initial
            start = time.perf_counter()
            outcomes = list(pool.map(verify, group)) if CHECKS == "concurrent" else list(map(verify, group))
            tests = time.perf_counter() - start
            if reference is None:
                reference = outcomes[0]
            assert all(x == reference for x in outcomes)
            for path in group:
                invoke(repo, "git", "worktree", "remove", "--force", path)
            print(json.dumps(dict(mode=mode, agents=count, trial=trial, tests=CHECKS, install_s=round(duration, 4),
                  cpu_s=round(cost, 4), extra_bytes=added, verify_s=round(tests, 4), passed=reference[0],
                  digest=reference[1])), flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=STORE.parent) as tmp:
        measure(Path(sys.argv[1]).resolve(), Path(tmp))
