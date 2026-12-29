"""Run identical checks from four trusted worktrees. Use a fresh systemd unit per batch."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, statistics, sys, time
import worktrees as wt

base=wt.STORE.parent
trees=[base/f"client{i}" for i in range(4)]
mode=sys.argv[5]


def prepare():
    source=Path(sys.argv[1]).resolve()
    repo=base/"repo"
    wt.invoke(base, "git", "clone", "-q", "--bare", "--no-hardlinks", source, repo)
    for path in trees:
        wt.invoke(repo, "git", "worktree", "add", "-q", "--detach", path, "HEAD")
        wt.install(path, "default")
        print(json.dumps(dict(project=wt.SUITE, reference=wt.verify(path))),flush=True)


def schedule():
    # In each column, each mode occupies each position once.
    order=["ordinary", "two", "queue", "two_one"]
    for index,pattern in enumerate(["0132", "1203", "2310", "3021"]):
        for quota,limit in ([(400,8192),(200,3072)] if index%2==0 else [(200,3072),(400,8192)]):
            for pos in pattern:
                print(order[int(pos)],index,quota,limit)


def measure():
    trial,quota,limit=map(int,sys.argv[6:])
    assert mode in ("ordinary","two","queue","two_one")
    parent=Path("/sys/fs/cgroup")/Path("/proc/self/cgroup").read_text().strip().split("::")[1].lstrip("/")
    assert int((parent/"memory.max").read_text())==limit*2**20
    value,period=map(int,(parent/"cpu.max").read_text().split())
    assert value*100==quota*period
    def cpu():
        return int((parent/"cpu.stat").read_text().split()[1])
    def check(path):
        workers=1 if mode=="two_one" else None
        lock=None
        if mode=="queue":
            lock=Path(wt.invoke(path,"git","rev-parse","--path-format=absolute","--git-common-dir").strip())
            assert lock.samefile(base/"repo")
        (path/"report.json").unlink(missing_ok=True)
        try:
            count,digest=wt.verify(path,workers,lock)
        except (RuntimeError,AssertionError):
            count,digest=0,""
        return dict(passed=count, digest=digest, seconds=round(time.perf_counter()-start,4))

    before=cpu()
    start=time.perf_counter()
    with ThreadPoolExecutor(2 if mode in ("two","two_one") else 4) as pool:
        results=list(pool.map(check,trees))
    elapsed=[r["seconds"] for r in results]
    print(json.dumps(dict(project=wt.SUITE,mode=mode,trial=trial,quota=quota,limit_mib=limit,
        first=min(elapsed),avg=round(statistics.mean(elapsed),4),last=max(elapsed),
        cpu_s=(cpu()-before)/1e6, peak=int((parent/"memory.peak").read_text()),
        verified=all(r["passed"] for r in results),clients=results)),flush=True)

if mode=="prepare":prepare()
elif mode=="schedule":schedule()
else:measure()
