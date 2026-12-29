"""Compare a fresh build, a copy of a ready build and a writable overlay."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os, sys, subprocess as sp, json, hashlib, time, tempfile

script=Path(__file__).resolve().parent/"scratch.sh"
revision="51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf"
group=Path("/sys/fs/cgroup")/Path("/proc/self/cgroup").read_text().strip().split("::")[1].lstrip("/")
assert group.name.endswith((".scope",".service"))
source=Path(sys.argv[1]).resolve()

def cpu():
    fields=dict(line.split() for line in (group/"cpu.stat").read_text().splitlines())
    return int(fields["usage_usec"])/1e6

def run(path,*args,data=b"",status=0):
    r=sp.run(args,cwd=path,input=data,capture_output=True,timeout=300,
             env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","HOME":str(path),"TZ":"UTC"})
    if r.returncode!=status and not (status==143 and r.returncode==-15):
        print(r.stdout[-1000:],r.stderr[-1600:],file=sys.stderr)
        raise RuntimeError((args[0],status,r.returncode))
    return r.stdout

def size(path):
    return int(run(path,"du","-s","-B1",".").split()[0])

def prepare(root):
    run(source,"git","clone","-q","--no-hardlinks",source,root)
    run(root,"./configure")

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

# Each real, incremental edit has its own expected output. The old library must fail first.
session=r"""
set -euo pipefail
i=$1
test -f README && test ! -e issue-link
cat > probe.c <<C
#include <stdio.h>
#include "zlib.h"
int main(void) { return puts(zError(Z_DATA_ERROR)) == EOF; }
C
cc probe.c libz.a -o probe
test "$(./probe)" = "data error"
sed -i "s/\"data error\"/\"data error $i\"/" zutil.c
make -s -j1 test test64 > test.log
test "$(grep -c 'test OK' test.log)" = 3
cc probe.c libz.a -o probe
test "$(./probe)" = "data error $i"
./minigzip < libz.a | ./minigzip -d | cmp - libz.a
git mv README "README$i"
git rm -q -- FAQ
ln -s "README$i" issue-link
printf '\0\1\2%s' "$i" > "sample$i"
git add -- zutil.c probe.c issue-link "sample$i"
git diff --binary --cached HEAD
"""

def verify(base,patch,i):
    idx=str(base/f"expect-{i}")
    def git(*args,data=b""):
        return run(source,"env","GIT_INDEX_FILE="+idx,"git",*args,data=data)
    git("read-tree","HEAD")
    git("apply","--cached","-",data=patch)
    assert git("show",f":sample{i}")==bytes([0,1,2])+str(i).encode()
    assert git("show",":issue-link")==f"README{i}".encode()
    assert git("ls-files","-s","issue-link").startswith(b"120000")
    assert git("show",f":README{i}")== (source/"README").read_bytes()
    assert git("ls-files","FAQ","README")==b""
    assert f'"data error {i}"'.encode() in git("show",":zutil.c")
    return git("write-tree").decode().strip()

def build(path):
    text=run(path,"make","-s","-j1","test","test64")
    assert text.count(b"test OK")==3

def trial(seed,folder,mode,i):
    tree=folder/f"agent{i}"
    launcher=[]
    if mode=="overlay":
        tree=seed
        launcher=["bash",script]
    elif mode=="plain":
        prepare(tree)
        run(tree,'make','-s','-j1','libz.a')
    elif mode=="copy":
        run(folder,"cp","-a","--reflink=auto",seed,tree)
    else:
        raise ValueError(mode)
    return run(tree,*launcher,"bash","-s","--",str(i),data=session.encode())

def main(tmp):
    assert run(source,"git","rev-parse","HEAD").decode().strip()==revision
    seed=tmp/"seed"
    initial=cpu()
    start=time.monotonic()
    prepare(seed)
    build(seed)
    elapsed=time.monotonic()-start
    report=dict(prepare_s=round(elapsed,4),prepare_cpu_s=round(cpu()-initial,4),seed_bytes=size(seed))
    print(json.dumps(report),flush=True)
    tracked=[seed/p for p in ("zutil.c","README","FAQ","libz.a",".git/index")]
    before=list(map(digest,tracked))
    modes=["plain","copy","overlay"]
    if "--copy" in sys.argv or "--local" in sys.argv:
        modes.pop()
    else:
        # Also test nonzero status, a signal and cleanup on the failure path.
        for code,status in (("exit 17",17),("kill -TERM $$",143)):
            run(seed,"bash",script,"bash","-c","rm README && "+code,status=status)
            assert list(map(digest,tracked))==before
    expected={}
    with ThreadPoolExecutor(4) as pool:
        for t,order in enumerate(["012","120","201","210","021","102"]):
            for n in ([1,4] if t%2==0 else [4,1]):
                if "--local" in sys.argv and (t or n>1):
                    continue
                for j in (order if len(modes)==3 else ("01" if t%2==0 else "10")):
                    if int(j)>=len(modes):continue
                    mode=modes[int(j)]
                    root=tempfile.TemporaryDirectory(dir=tmp)
                    folder=Path(root.name)
                    prev=cpu()
                    start=time.monotonic()
                    patches=list(pool.map(lambda i: trial(seed,folder,mode,i),range(n)))
                    wall=time.monotonic()-start
                    cost=cpu()-prev
                    after=size(folder)
                    trees=[verify(folder,p,i) for i,p in enumerate(patches)]
                    assert len(set(trees))==n
                    assert all(expected.setdefault(i,h)==h for i,h in enumerate(trees))
                    assert before==list(map(digest,tracked))
                    assert not (seed/"issue-link").exists()
                    start=time.monotonic()
                    root.cleanup()
                    print(json.dumps(dict(mode=mode,trial=t,agents=n,wall_s=round(wall,4),cpu_s=round(cost,4),
                         cleanup_s=round(time.monotonic()-start,4),view_bytes=after,trees=trees)),flush=True)

with tempfile.TemporaryDirectory() as d:
    main(Path(d))
