"""Disposable workspaces on an immutable checkout with identical installed dependencies."""
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from scoped import change, expand, git, module, test, wt

script = Path(__file__).resolve()
node = Path(shutil.which("node")).parent
source = Path(sys.argv[1]).resolve()
modes = ("linked","overlay","temporary")


def exercise(tree,out,index,red):
    assert not git(tree,"status","--porcelain")
    passed,digest = change(tree,red)
    edited = expand(tree,False,index)
    patch = subprocess.check_output(["git","diff","--cached","--binary","HEAD"],cwd=tree)
    (out/"export.patch").write_bytes(patch)
    result=dict(tree=edited,passed=passed,digest=digest,patch=hashlib.sha256(patch).hexdigest())
    (out/"result.json").write_text(json.dumps(result))


def run(mode,slot,seed,i,red):
    out=slot/"output"
    out.mkdir()
    if mode=="linked":
        tree=slot/"worktree"
        git(source,"worktree","add","-q","--detach",tree,"HEAD")
        wt.install(tree,"default")
        exercise(tree,out,i,red)
    else:
        cmd=["bwrap","--unshare-all","--die-with-parent","--new-session","--clearenv",
             "--dev","/dev","--proc","/proc","--tmpfs","/tmp"]
        for name in ("/usr","/bin","/lib","/lib64","/etc/passwd","/etc/group","/etc/ld.so.cache",str(node)):
            cmd+=["--ro-bind",name,name]
        cmd+=["--ro-bind",str(script.parent),"/driver","--bind",str(out),"/output",
              "--setenv","PATH",str(node)+":/usr/bin:/bin","--setenv","LANG","C.UTF-8",
              "--setenv","HOME","/tmp","--setenv","USER",os.environ["USER"],
              "--overlay-src",str(seed)]
        if mode=="temporary":
            cmd+=["--tmp-overlay",str(seed)]
        else:
            for d in ("upper","work"):
                (slot/d).mkdir()
            cmd+=["--overlay",str(slot/"upper"),str(slot/"work"),str(seed)]
        cmd+=["--chdir",str(seed),"--","python3","-B","/driver/overlay.py",".","/tmp","dependencies",
              "concurrent","child",str(i),str(int(red))]
        subprocess.run(cmd,cwd=slot,stdin=subprocess.DEVNULL,check=True,timeout=220)
    return json.loads((out/"result.json").read_text())


def verify(slot,expected):
    # Apply every resulting patch independently to a fresh Git index.
    env=dict(os.environ,GIT_INDEX_FILE=str(slot/"expected-index"))
    def compare(*args):
        return subprocess.check_output(["git",*args],cwd=source,env=env).decode().strip()
    compare("read-tree","HEAD")
    compare("apply","--cached",str(slot/"output/export.patch"))
    assert compare("write-tree")==expected
    assert sorted(compare("diff","--cached","--name-only").splitlines())==sorted(["docs/README.md",str(module),str(test)])


def main(tmp):
    seed=tmp/"seed"
    before=wt.size(wt.STORE)
    start_cpu=wt.cpu()
    start=time.monotonic()
    git(tmp,"clone","-q","--no-hardlinks",source,seed)
    wt.install(seed,"default")
    assert not git(seed,"status","--porcelain")
    head=git(seed,"rev-parse","HEAD")
    assert head==git(source,"rev-parse","HEAD")
    setup=dict(seed_s=round(time.monotonic()-start,4),seed_cpu_s=round(wt.cpu()-start_cpu,4),
               seed_bytes=wt.size(wt.STORE,seed)-before)
    assert len(git(seed,"ls-files").splitlines())==41725
    print(json.dumps(setup),flush=True)
    truth={}
    plan=[(1,-1,m) for m in modes]
    for r,order in enumerate(("012","120","201","210","021","102")):
        for n in ([1,4] if r%2==0 else [4,1]):
            plan.extend((n,r,modes[int(k)]) for k in order)
    with ThreadPoolExecutor(4) as pool:
        for n,r,mode in plan:
            dirs=[tempfile.TemporaryDirectory(dir=tmp) for _ in range(n)]
            slots=[Path(d.name) for d in dirs]
            print(mode,n,r,file=sys.stderr,flush=True)
            before=wt.size(wt.STORE,source/".git")
            start_cpu=wt.cpu()
            start=time.monotonic()
            results=list(pool.map(lambda i:run(mode,slots[i],seed,i,r<0), range(n)))
            wall=time.monotonic()-start
            cpu=wt.cpu()-start_cpu
            views=[p/"output" for p in slots]
            if mode!="temporary":
                views.extend(p/("worktree" if mode=="linked" else "upper") for p in slots)
            extra=wt.size(wt.STORE,source/".git",*views)-before
            assert len({v["tree"] for v in results})==n
            for i,v in enumerate(results):
                assert v["passed"]==198 and v==truth.setdefault(i,v)
                verify(slots[i],v["tree"])
            assert not git(seed,"status","--porcelain") and git(seed,"rev-parse","HEAD")==head
            assert not git(source,"status","--porcelain") and git(source,"rev-parse","HEAD")==head
            start=time.monotonic()
            for d,slot in zip(dirs,slots):
                if mode=="linked":
                    git(source,"worktree","remove","--force",slot/"worktree")
                d.cleanup()
            print(json.dumps(dict(mode=mode,agents=n,trial=r,wall_s=round(wall,4),cpu_s=round(cpu,4),
                                  cleanup_s=round(time.monotonic()-start,4),view_bytes=extra,results=results)),flush=True)


if len(sys.argv)>5:
    exercise(source,Path("/output"),int(sys.argv[6]),bool(int(sys.argv[7])))
else:
    with tempfile.TemporaryDirectory(dir=wt.STORE.parent) as d:
        main(Path(d))
