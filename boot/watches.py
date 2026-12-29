"""Real recursive file listeners in independent worktrees of the same checkout."""
import json, os, resource, select, subprocess as sp, sys, time
from pathlib import Path

def check(*cmd, cwd=None):
    return sp.check_output(cmd,cwd=cwd,stdin=sp.DEVNULL,timeout=80,text=True).strip()

def ready(p):
    # The distro program reports readiness once it has registered every directory.
    while True:
        if not select.select([p.stderr],[],[],40)[0]:
            raise TimeoutError("watch registration")
        line=p.stderr.readline()
        if line==b"Watches established.\n":return True
        if not line:
            return False
        if b"limit" in line or b"watches" in line and b"Failed" in line:
            print(line.decode().strip(),file=sys.stderr)

def instances(p):
    total=0
    for fd in Path(f"/proc/{p.pid}/fdinfo").iterdir():
        total+=fd.read_bytes().count(b"inotify wd:")
    return total

src=Path("code").resolve()
source=check("git","rev-parse","HEAD",cwd=src)
assert source=="5a750d1a8cbf7911424c0d3515eadaba4a784d44"
root=Path.cwd()
paths=[]
for n in range(12):
    dst=root/f"tree-{n}"
    check("git","worktree","add","-q","--detach",dst,"HEAD",cwd=src)
    assert check("git","status","--porcelain",cwd=dst)==""
    paths.append(dst)

output=dict(profile=sys.argv[1],revision=source,clients=len(paths),ready=0,observed=0,
            registered=[],register_ms=[],failed=[],
            nofile=resource.getrlimit(resource.RLIMIT_NOFILE))
monitors=[]
try:
    for i,path in enumerate(paths):
        t=time.perf_counter()
        p=sp.Popen(["inotifywait","--no-dereference","-rm","-e","close_write","--format","%f","."],
            cwd=path,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.PIPE,bufsize=0,env=dict(PATH="/usr/bin:/bin",LC_ALL="C"))
        monitors.append(p)
        if not ready(p):
            output["failed"].append([i,p.wait(timeout=4)])
            continue
        output["register_ms"].append(round(1000*(time.perf_counter()-t),2))
        output["registered"].append(instances(p))
        output["ready"]+=1
    for i,(path,p) in enumerate(zip(paths,monitors)):
        if p.poll() is not None:continue
        target=path/"apps/server/src"/f"new-{i}.ts"
        target.write_text(f"export const n = {i}\n")
        assert select.select([p.stdout],[],[],10)[0]
        assert p.stdout.readline().decode().strip()==target.name
        assert check("git","ls-files","--others","--exclude-standard",cwd=path)==str(target.relative_to(path))
        target.unlink()
        assert check("git","status","--porcelain",cwd=path)==""
        output["observed"]+=1
finally:
    for p in monitors:
        if p.poll() is None:p.terminate()
        p.wait(timeout=5)

print(json.dumps(output),flush=True)
assert output["observed"]==output["ready"] and output["ready"]>=1
if sys.argv[1]=="own":assert output["ready"]==len(paths)
