"""Check the installed JS runtimes after a clean T3 OS boot."""
from pathlib import Path
import hashlib, json, os, re, subprocess as sp, sys, time, tempfile

def command(*argv, cwd=None):
    return sp.check_output(argv,stdin=sp.DEVNULL,timeout=150,cwd=cwd).decode().strip()

home=Path.home()
folder=home/".local/share/vite-plus"
assert folder.is_dir() and not os.environ.get("VP_SETUP_NODE_VERSION")
def usage():
    return int(command("du","-sB1",str(folder)).split()[0])

def runtimes():
    files={}
    for f in sorted(folder.rglob("node")):
        if not f.is_file() or f.is_symlink() or not os.access(f,os.X_OK) or f.stat().st_size < (16<<20):
            continue
        v=command(str(f),"--version")
        assert v.startswith("v") and v[1:].replace(".","").isnumeric()
        files[v]=f.stat().st_size
    return files

out=dict(bytes_initial=usage(),node_initial=runtimes())
print(json.dumps({"phase":"initial",**out}),flush=True)
out["versions"]={}
for name in ("node","vp","npm","npx","pnpm","bun"):
    t=time.monotonic()
    text=sp.check_output([name,"--version"],stdin=sp.DEVNULL,stderr=sp.STDOUT,timeout=150).decode()
    version=re.search(r"v?\d+\.\d+\.\d+",text)
    assert version,(name,len(text))
    out["versions"][name]=dict(version=version[0],ms=round((time.monotonic()-t)*1000,2))
out.update(bytes_ready=usage(),node_ready=runtimes())
print(json.dumps({"phase":"ready",**out}),flush=True)
version=out["versions"]["node"]["version"]
with tempfile.TemporaryDirectory() as tmp:
    wd=Path(tmp)
    (wd/"lib.mjs").write_text("export const work = data => data.map(x=>x*x).join(',')\n")
    (wd/"check.mjs").write_text('''import {work} from "./lib.mjs"
import assert from "node:assert/strict"
import {gzipSync,gunzipSync} from "node:zlib"
import {createHash} from "node:crypto"
const payload=work(Array.from({length:32768}, (_,i)=>i))
const bytes=gunzipSync(gzipSync(payload))
assert.equal(bytes.toString(),payload)
console.log(createHash("sha256").update(bytes).digest("hex"))
''')
    expected=hashlib.sha256(",".join(str(x*x) for x in range(32768)).encode()).hexdigest()
    assert command("node","check.mjs",cwd=wd)==command("bun","check.mjs",cwd=wd)==expected
    (wd/"package.json").write_text('{"private":true,"scripts":{"verify":"node check.mjs"}}')
    assert command("npm","run","--silent","verify",cwd=wd)==expected
    pinned="24" if not version.startswith("v24.") else "22"
    (wd/".node-version").write_text(pinned+"\n")
    changed=command("node","--version",cwd=wd).splitlines()[-1]
    assert changed.startswith("v"+pinned+"."),changed
    assert command("node","check.mjs",cwd=wd)==expected
    assert command("node","--version")==version
    print(json.dumps(dict(phase="project",pinned=changed,restored=version,bytes=usage(),
                          installed=runtimes(),digest=expected)),flush=True)
