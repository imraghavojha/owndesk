"""Package discovery and installation planning in a fresh Ubuntu guest."""
from collections import Counter
import hashlib, json, os, shutil, socket, subprocess, sys, time
from pathlib import Path

assert socket.gethostname()=="code-test"
subprocess.run(["systemd-detect-virt","--vm","--quiet"], check=True)
fmt = Counter()
for p in Path("/var/lib/apt/lists").glob("*_Packages*"):
    if p.is_file():
        fmt[p.name.split("_Packages")[-1] or "raw"]+=p.stat().st_size


def run(*cmd):
    return subprocess.check_output(cmd,stdin=subprocess.DEVNULL,timeout=60,env=dict(PATH="/usr/bin:/bin",LC_ALL="C"))


def size(path):
    return int(run("du","-s","-B1",path).split()[0])


os.sync()
report=dict(profile=sys.argv[1], root_bytes=shutil.disk_usage("/").used, indexes=fmt,
            apt_lists=size("/var/lib/apt/lists"), cache=size("/var/cache/apt"), reads={})
for name,cmd in (("names",["apt-cache","pkgnames"]), ("lookup",["apt-cache","show","cmake"]),
                 ("plan",["apt-get","-s","install","cmake","ninja-build"])):
    times=[]
    digests=set()
    for trial in range(4):
        start=time.perf_counter()
        out=run(*cmd)
        times.append(round(1000*(time.perf_counter()-start),2))
        if name=="names":
            lines=sorted(out.splitlines())
            assert b"cmake" in lines and b"ninja-build" in lines
            report["count"]=len(lines)
            out=b"\n".join(lines)
        else:
            assert b"cmake" in out
        digests.add(hashlib.sha256(out).hexdigest())
    assert len(digests)==1
    report["reads"][name] = dict(ms=times, sha256=digests.pop())
print(json.dumps(report))
