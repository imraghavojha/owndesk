"""Verify package discovery, retrieval and update plans on the installed workstation."""
from pathlib import Path
from collections import Counter
import hashlib, json, os, shutil, socket, subprocess as sp, sys, time

assert socket.gethostname()=="t3os-vm" and os.getuid()==0
assert Path("/var/lib/t3os/done").is_file()
sp.run(["systemd-detect-virt","--vm","--quiet"],check=True)
def run(*args):
    return sp.check_output(args,stdin=sp.DEVNULL,timeout=120,env=dict(PATH="/usr/bin:/bin",LC_ALL="C"))

os.sync()
base=Path("/var/lib/apt/lists")
sizes=Counter()
hashes=[]
for file in sorted(base.glob("*")):
    if not file.is_file(): continue
    sizes[file.suffix if file.suffix in {".gz",".lz4",".xz",".zst"} else "raw"]+=file.stat().st_size
    if "_Packages" in file.name or "_Translation-" in file.name:
        hashes.append(hashlib.sha256(run("/usr/lib/apt/apt-helper","cat-file",file)).digest())
assert hashes
report=dict(profile=sys.argv[1],phase=sys.argv[2],root_bytes=shutil.disk_usage("/").used,indexes=sizes,
            contents=hashlib.sha256(b"".join(sorted(hashes))).hexdigest(),index_count=len(hashes),
            packages=hashlib.sha256(run("dpkg-query","-W")).hexdigest(),reads={})
for name,cmd in (("names",["apt-cache","pkgnames"]),("search",["apt-cache","search","--names-only","^cmake"]),
                 ("show",["apt-cache","show","cmake"]), ("plan",["apt-get","-s","install","cmake","ninja-build"])):
    times=[]
    digests=set()
    for i in range(8):
        start=time.monotonic()
        data=run(*cmd)
        times.append(round(1000*(time.monotonic()-start),2))
        if name=="names":
            names=sorted(data.splitlines())
            assert b"cmake" in names and b"ninja-build" in names
            report["count"]=len(names)
            data=b"\n".join(names)
        else:
            assert b"cmake" in data
        digests.add(hashlib.sha256(data).hexdigest())
    assert len(digests)==1
    report["reads"][name]=dict(ms=times,sha256=digests.pop())
print(json.dumps(report))
