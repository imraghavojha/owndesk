"""Apply four worker edits on top of the owner's unfinished work and retain that staging area."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib,json,os,sys,tempfile,time
from assign import run, paths, testcmd, scripts, edits, replace

def owner_state(owner):
    return tuple(run(owner,"git",*args) for args in [
        ("rev-parse","HEAD"), ("diff","--cached","--binary"), ("diff","--binary"),
        ("status","--porcelain"), ("stash","list")])

def trial(owner,root,method,iteration,parallel,initial,source,files):
    def task(i):
        work=root/f"job{i}"
        if method=="snapshot":
            run(owner,"owndesk","--snapshot",work,*files)
        elif method=="copy":
            work.mkdir()
            run(owner,"cp","-a","--parents","--",*files,work)
            run(work,"git","init","-qb","main")
            run(work,"git","add","-f","--",*files)
            run(work,"git","-c","user.name=Worker","-c","user.email=worker@localhost","commit","-qm","Working copy")
        elif method=="plain":
            run(owner,"git","worktree","add","--quiet","--detach",work,base)
        elif method=="switch":
            run(owner,"owndesk","--worktree",work,scripts)
            run(work,"git","switch","--quiet","--detach",base)
        else:
            raise ValueError(method)
        if method in {"snapshot","copy"}:
            assert run(work,"git","rev-list","--count","HEAD").strip()==b"1"
        else:
            assert run(work,"git","rev-parse","HEAD").strip().decode()==base
        assert all((work/f).read_bytes()==(owner/f).read_bytes() for f in files)
        assert not (work/"local-only").exists()
        assert not run(work,"git","status","--porcelain")
        return work

    def edit(i):
        work=workers[i]
        module,test=paths(i)
        before,after=edits(i,work)
        red=run(work,*testcmd(i).split(),bad=True)
        assert (b"FAILED (failures=1)" if i==0 else b"fail 1") in red,red[-450:]
        replace(work/module,before,after)
        patch=run(work,"agent-check","--scope",scripts,"--files",module,test,"--",testcmd(i))
        assert patch==run(work,"git","diff","--binary","HEAD","--",module,test)
        assert b"+MAX_ENTRIES = 40_000" not in patch
        path=root/f"{i}.patch"
        path.write_bytes(patch)
        return path

    now=time.monotonic
    start=now()
    base=None if method in {"snapshot","copy"} else run(owner,"git","stash","create").strip().decode() or "HEAD"
    ready=now()
    with ThreadPoolExecutor(parallel) as pool:
        workers=list(pool.map(task,range(4)))
        setup=now()
        patches=list(pool.map(edit,range(4)))
    edited=now()
    final=run(workers[0],"agent-check","--scope",scripts,"--combine",*patches,
              "--","-j",str(parallel),*(testcmd(i) for i in range(4)))
    assert final.count(b"diff --git ")==8 and b"+MAX_ENTRIES = 40_000" not in final
    checked=now()
    assert initial==owner_state(owner)
    run(owner,"git","apply","--check","-",data=final)
    run(owner,"git","apply","-",data=final)
    assert run(owner,"git","diff","--cached","--binary")==initial[1]
    for i in range(4):
        for p in paths(i):
            assert (owner/p).read_bytes()==(workers[i]/p).read_bytes()
    run(owner,"agent-check","-j",str(parallel),*(testcmd(i) for i in range(4)))
    delivered=now()
    count=sum(line.startswith(b"H ") for line in run(workers[0],"git","ls-files","-t").splitlines())
    assert count==len(files)
    digest=hashlib.sha256(run(owner,"git","diff","--full-index","HEAD")).hexdigest()
    run(owner,"git","apply","-R","-",data=final)
    assert owner_state(owner)==initial and (owner/"local-only").read_text()=="private"
    if method not in {"snapshot","copy"}:
        for w in workers:
            run(owner,"git","worktree","remove","--force",w)
    out=dict(source=source,trial=iteration,method=method,jobs=parallel,digest=digest,files=count,patch_bytes=len(final))
    for label,a,b in [("snapshot",start,ready),("setup",ready,setup),("edit",setup,edited),
                      ("check",edited,checked),("apply",checked,delivered),("total",start,delivered)]:
        out[label+"_ms"]=round((b-a)*1000)
    print(json.dumps(out),flush=True)

def main(repo,repeat,jobs,source,methods):
    with tempfile.TemporaryDirectory() as folder:
        d=Path(folder)
        owner=d/"owner"
        run(d,"git","clone","-q","-n","--shared",repo.resolve(),owner)
        if source=="sparse":
            run(owner,"git","sparse-checkout","set","--cone",scripts)
        else:
            assert source=="full"
        run(owner,"git","checkout","-q","--detach","HEAD")
        run(owner,"git","config","user.name","Worker")
        run(owner,"git","config","user.email","worker@localhost")
        (owner/"local-only").write_text("private")
        module=owner/paths(0)[0]
        replace(module,"MAX_ENTRIES = 50_000","MAX_ENTRIES = 45_000")
        run(owner,"git","add",paths(0)[0])
        replace(module,"MAX_ENTRIES = 45_000","MAX_ENTRIES = 40_000")
        # Match Git's cone, including tracked files directly in its parent directories.
        all_files=run(owner,"git","ls-files","-z").decode().split("\0")[:-1]
        files=[f for f in all_files if f.startswith(scripts+"/") or Path(f).parent in Path(scripts).parents]
        assert len(files)==53
        initial=owner_state(owner)
        assert initial[1] and initial[2]
        for i in range(repeat):
            for n in range(len(methods)):
                with tempfile.TemporaryDirectory(dir=d) as root:
                    trial(owner,Path(root),methods[(i+n)%len(methods)],i,jobs,initial,source,files)
if __name__=="__main__":
    main(Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4],sys.argv[5:])
