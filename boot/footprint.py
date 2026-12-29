"""Measure fresh disposable VMs. Emit only known categories and aggregate values."""
import collections, hashlib, json, os, shutil, stat, subprocess as sp, sys
from pathlib import Path

user=Path(sys.argv[1]).resolve()
assert user.parent==Path("/home") and user.name=="tester" and os.geteuid()==0
roots={"system":Path("/"),"users":Path("/home"),"data":Path("/var/lib/t3")}
assert all(p.is_mount() for p in roots.values())
breakdown={
  "system":"/var/lib/apt/lists /var/lib/dpkg /var/cache/apt /var/log /var/cache /var/lib /var /usr/lib/modules /usr/lib/firmware /usr/lib /usr/share/doc /usr/share/locale /usr/share/fonts /usr/share /usr/local /usr/bin /usr /opt /etc /root /tmp".split(),
  "users":".codex .claude .cache/ms-playwright .cache/uv .cache .local/share/claude .local/share/pnpm .local/share/vite-plus .local/share .local/bin .local .t3 .npm .bun .cargo .rustup .fnm .opencode .config .vite-plus go".split(),
  "data":[]}
def record(area,**fields):
    print(json.dumps(dict(category=area,**fields)),flush=True)

def visit(area,path):
    categories=[(str(user/sub) if area=="users" else sub,sub) for sub in breakdown[area]]
    counts=collections.Counter()
    large=collections.defaultdict(list)
    device=path.stat().st_dev
    seen=set()
    def collect(file,st):
        if st.st_dev!=device or st.st_ino in seen: return
        seen.add(st.st_ino)
        category=next((k for prefix,k in categories if file==prefix or file.startswith(prefix+"/")),"other")
        counts[category]+=st.st_blocks*512
        if stat.S_ISREG(st.st_mode) and st.st_size >= 1048576 and (
            file.startswith("/usr/") or file.startswith("/opt/") or
            (area=="users" and category not in ["other",".config"])):
            large[st.st_size].append(file)
    for parent,dirs,files in os.walk(path):
        if os.lstat(parent).st_dev!=device:
            dirs.clear()
            continue
        collect(parent,os.lstat(parent))
        for name in files:
            file=os.path.join(parent,name)
            try: collect(file,os.lstat(file))
            except FileNotFoundError: pass
    copies=0
    for size,items in large.items():
        if len(items)<2:continue
        hashes=set()
        for name in items:
            try:
                with open(name,"rb") as f:
                    digest=hashlib.file_digest(f,"sha256").digest()
            except FileNotFoundError: continue
            if digest in hashes:copies+=size
            hashes.add(digest)
    record(area,used=shutil.disk_usage(path).used,blocks=sum(counts.values()),by_path=dict(counts),
           duplicate_logical_bytes=copies,inodes=len(seen))

os.sync()
for area,path in roots.items():visit(area,path)
def run(*args):
    return sp.check_output(args,text=True,stdin=sp.DEVNULL,timeout=90)

fmt=collections.Counter()
for f in Path("/var/lib/apt/lists").glob("*_Packages*"):
    if f.is_file(): fmt[f.name.split("_Packages")[-1] or "raw"]+=f.stat().st_size
record("apt",indexes=fmt,packages=len(run("apt-cache","pkgnames").splitlines()))
units=["t3os-firstboot.service","ssh.service","systemd-user-sessions.service"]
for unit in units:
    props=run("systemctl","show",unit,"-p","MemoryCurrent,CPUUsageNSec,ActiveState")
    record(unit,**dict(line.split("=",1) for line in props.splitlines() if "=" in line))
