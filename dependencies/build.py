"""Independent builds of unchanged and changed upstream revisions in new paths."""
from pathlib import Path
import hashlib, itertools, json, os, re, resource, shutil, subprocess, sys, tempfile, time

def run(cwd, env, *cmd, data=b""):
    result = subprocess.run(cmd, cwd=cwd, env=env, input=data, capture_output=True, timeout=360)
    if result.returncode:
        print(result.stdout[-1800:].decode(errors="replace"), result.stderr[-1400:].decode(errors="replace"), file=sys.stderr)
        raise RuntimeError((str(cmd[0]), result.returncode))
    return result.stdout


def stats(path, env):
    info = run(path, env, "ccache", "--print-stats")
    keys = {k: int(v) for k, v in (s.split() for s in info.decode().splitlines())}
    return keys["direct_cache_hit"] + keys["preprocessed_cache_hit"], keys["cache_miss"]


def cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_stime + r.ru_utime


def measure(base, source, project, mode, label, sequence, revision):
    env = {"PATH":"/usr/bin:/bin", "HOME":str(base), "LC_ALL":"C", "TZ":"UTC"}
    # All modes use exactly this path within a round. Every round has a new path.
    folder = base / f"agent{sequence}"
    path = folder / "src"
    bin_dir = folder / "out"
    shutil.copytree(source, path, ignore=shutil.ignore_patterns(".git"))
    if mode != "plain":
        cache = base / (project + "-" + mode)
        cache.mkdir(exist_ok=True)
        env["CCACHE_DIR"] = str(cache)
        if mode == "root":
            env["CCACHE_BASEDIR"] = str(folder)
        if project == "fmt":
            env["CMAKE_CXX_COMPILER_LAUNCHER"] = "ccache"
        else:
            env["CC"] = "ccache gcc"
        before = stats(path, env)
    if project == "fmt":
        conf = ["cmake", "-S", ".", "-B", "../out", "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release"]
        build = ["cmake", "--build", "../out", "-j2", "--target", "format-test"]
        program = bin_dir / "bin/format-test"
        tests = [program]
    else:
        conf, build, tests = ["./configure"], ["make", "-j2"], ["make", "test"]
        program = path / "minigzip"
    elapsed = []
    cpu_base = cpu()
    for cmd in (conf, build, tests):
        start = time.perf_counter()
        report = run(path, env, *cmd)
        elapsed.append(time.perf_counter()-start)
    cpu_s = cpu() - cpu_base
    if project == "fmt":
        checks = int(re.search(rb"\[\s+PASSED\s+\] (\d+) tests?", report)[1])
        assert checks >= 100
    else:
        checks = report.count(b"test OK")
        assert checks == 3
        text = (path / "zlib.h").read_bytes()
        compressed = run(path, env, program, "-c", data=text)
        assert run(path, env, "gzip", "-dc", data=compressed) == text
    binary = program.read_bytes()
    hits = misses = size = 0
    if mode != "plain":
        after = stats(path, env)
        hits, misses = (a-b for a,b in zip(after,before))
        size = int(run(path, env, "du", "-s", "-B1", cache).split()[0])
    def digest(b):
        return hashlib.sha256(b).hexdigest()
    value = dict(project=project, mode=mode, label=label, round=sequence, sha=revision, passed=checks,
                 configure=round(elapsed[0],4), build=round(elapsed[1],4), test=round(elapsed[2],4),
                 total=round(sum(elapsed),4), cpu=round(cpu_s,4), hits=hits, misses=misses,
                 disk_bytes=size, binary=digest(binary), absolute=str(folder).encode() in binary)
    shutil.rmtree(folder)
    return value


def main(temp):
    base = Path(temp)
    for project in ("zlib", "fmt"):
        expected = {}
        rows = []
        labels = [("cold", "old"), ("repeat", "old"), ("change", "new"), ("repeat", "new"),
                  ("return", "old"), ("return", "new")]
        for i, order in enumerate(itertools.permutations(("plain","default","root"))):
            label, version = labels[i]
            src = (Path(project + "-" + version)).resolve()
            rev = subprocess.check_output(["git","-C",src,"rev-parse","HEAD"],text=True).strip()
            results = {mode: measure(base,src,project,mode,label,i,rev) for mode in order}
            controls = results["plain"]
            for mode, row in results.items():
                assert row["passed"] == expected.setdefault(rev, controls["passed"])
                if mode == "default":
                    assert row["binary"] == controls["binary"]
                if mode == "root":
                    assert row["binary"] == expected.setdefault(("root",rev), row["binary"])
                row["equals_plain"] = row["binary"] == controls["binary"]
                print(json.dumps(row),flush=True)
                rows.append(row)
        assert len({r["sha"] for r in rows}) == 2
        assert all(len({r["binary"] for r in rows if r["mode"]==k}) >= 2 for k in ("plain","default","root"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        main(temp)
