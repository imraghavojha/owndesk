"""Prepared worktrees, persistent overlays, disposable overlays and whole-checkout copies."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, sys, tempfile, time
from overlay import allocated, exercise, git, module, run, source, usage, verify, wt

base = wt.STORE.parent
fs = sys.argv[5]
assert fs in ("xfs","ext4")
assert wt.invoke(base,"findmnt","-n","-o","FSTYPE","-T",base).strip()==fs
assert source.stat().st_dev==base.stat().st_dev
modes = ["pool","copy","overlay","temporary"]


def used():
    wt.invoke(base,"sync","-f",base)
    return allocated(base)


def prepare(tree):
    git(source,"worktree","add","--detach","-q",tree,"HEAD")
    wt.install(tree,"default")
    assert not git(tree,"status","--porcelain")


def start():
    return used(),usage(),time.monotonic()


def finish(t):
    return dict(wall_s=round(time.monotonic()-t[2],5),cpu_s=round(usage()-t[1],5),bytes=used()-t[0])


def trial(pool,roots,seed,tmp):
    truth={}
    schedule=[(1,-1,mode) for mode in modes]
    for t,order in enumerate(("0132","1203","2310","3021")):
        for n in ([1,4] if t%2==0 else [4,1]):
            schedule.extend((n,t,modes[int(k)]) for k in order)
    for n,t,mode in schedule:
        print(fs,mode,n,t,file=sys.stderr,flush=True)
        folders=[tempfile.TemporaryDirectory(dir=tmp) for i in range(n)]
        dirs=[Path(d.name) for d in folders]
        iteration=t+1
        def worker(i):
            slot=dirs[i]
            key=iteration*10+i
            if mode in ("overlay","temporary"):
                return run(mode,slot,seed,key,t<0)
            if mode=="copy":
                tree=slot/"tree"
                option="--reflink=always" if fs=="xfs" else "--reflink=auto"
                wt.invoke(slot,"cp","-a",option,seed,tree)
                assert (tree/module).stat().st_ino!=(seed/module).stat().st_ino
            else:
                tree=roots[i]
            out=slot/"output"
            out.mkdir()
            exercise(tree,out,key,t<0)
            return json.loads((out/"result.json").read_text())

        before=start()
        results=list(pool.map(worker,range(n)))
        data=finish(before)
        data["tmp_bytes"]=sum(int((d/"output/tmp-bytes").read_text()) for d in dirs) if mode=="temporary" else 0
        assert len({v["tree"] for v in results})==n
        for i,v in enumerate(results):
            assert v==truth.setdefault((iteration,i),v) and v["passed"]==198
            verify(dirs[i],v["tree"])
        for tree in (source,seed):
            assert not git(tree,"status","--porcelain")
            assert git(tree,"rev-parse","HEAD")==revision
        def clean(i):
            if mode=="pool":
                tree=roots[i]
                (tree/"report.json").unlink()
                git(tree,"restore","--source=HEAD","--staged","--worktree",".")
                assert not git(tree,"status","--porcelain")
            folders[i].cleanup()
        before=start()
        list(pool.map(clean,range(n)))
        cleanup=finish(before)
        print(json.dumps(dict(mode=mode,trial=t,agents=n,results=results,cleanup=cleanup,**data)),flush=True)


revision=git(source,"rev-parse","HEAD")
assert len(git(source,"ls-files").splitlines())==41725
assert not git(source,"status","--porcelain")
with tempfile.TemporaryDirectory(dir=base) as folder, ThreadPoolExecutor(4) as pool:
    tmp=Path(folder)
    roots=[tmp/f"agent{i}" for i in range(4)]
    seed=tmp/"seed"
    start_seed=start()
    git(tmp,"clone","-q","--no-hardlinks",source,seed)
    wt.install(seed,"default")
    assert not git(seed,"status","--porcelain")
    setup=finish(start_seed)
    start_pool=start()
    list(pool.map(prepare,roots))
    print(json.dumps(dict(fs=fs,seed=setup,pool=finish(start_pool))),flush=True)
    trial(pool,roots,seed,tmp)
    for tree in roots:
        git(source,"worktree","remove","--force",tree)
