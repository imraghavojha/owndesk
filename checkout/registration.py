"""A comparison of complete Git adds and serial registration in disposable test repos."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from checkout import add, git, cpu, report, ENV
import itertools, os, sys, time, tempfile, threading, subprocess

clock=time.monotonic
source=Path(sys.argv[1]).resolve()
rounds=int(sys.argv[2])
with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(8) as pool:
    base=Path(tmp)
    repo=base/"fixture"
    git(base,"clone","--quiet","--bare","--no-hardlinks","--no-tags",source,repo)
    expected=git(repo,"rev-parse","HEAD^{tree}")
    report(version=git(repo,"version").decode().strip(),tree=expected.decode().strip(),
           files=git(repo,"ls-tree","-rz","--name-only","HEAD").count(b"\0"),
           cpus=len(os.sched_getaffinity(0)),filesystem=subprocess.check_output(
               ["stat","-fc","%T",str(base)],text=True).strip())
    # Compare hook arguments as well as content. The split form changes the old commit.
    hook=repo/"hooks/post-checkout"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$PWD/../hook-${PWD##*/}"\n')
    hook.chmod(0o755)
    commit=git(repo,"rev-parse","HEAD").decode().strip()
    serial=threading.Lock()
    for dry,count,repeats in [(True,8,rounds*20),(False,4,rounds)]:
        paths=[base/f"agent-{i}" for i in range(count)]
        for t in range(repeats):
            for arm in (["parallel"] if dry else list(itertools.permutations(["parallel","split","locked"]))[t%6]):
                ready=threading.Barrier(count)
                def start(path):
                    ready.wait(timeout=30)
                    if arm=="parallel":
                        r=add(repo,path,populate=not dry)
                    else:
                        with serial:
                            r=add(repo,path,populate=arm=="locked")
                        if arm=="split":
                            git(path,"checkout","--quiet")
                    return r
                before=cpu()
                t0=clock()
                retries=sum(pool.map(start,paths))
                wall=clock()-t0
                cost=cpu()-before
                for p in paths:
                    log=base/("hook-"+p.name)
                    if dry:
                        assert not log.exists() and (p/".git").exists()
                    else:
                        old,new,changed=log.read_text().splitlines()
                        assert new==commit and changed=="1" and old==(commit if arm=="split" else "0"*len(commit))
                        log.unlink()
                        assert not git(p,"status","--porcelain")
                        separate=dict(ENV,GIT_INDEX_FILE=str(base/"checked"))
                        git(p,"add","-f","--",".",env=separate)
                        assert git(p,"write-tree",env=separate)==expected
                        (base/"checked").unlink()
                for p in paths:
                    git(repo,"worktree","remove","--force",p)
                report(arm="register" if dry else arm,agents=count,trial=t,retries=retries,
                       wall_ms=round(1000*wall,2),cpu_ms=round(1000*cost,2),verified=True)
