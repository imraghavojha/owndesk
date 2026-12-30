"""Time four real edits to copies of selected, uncommitted T3 Code sources."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib, json, os, shutil, subprocess as sp, sys, tempfile, time

clock=time.monotonic
scripts=".github/scripts"
names=["stage-preview-bundle","release-version","check-nightly-release","thread-transfer-report"]
def paths(i):
    ext="py" if i==0 else "cjs"
    return [f"{scripts}/{names[i]}{part}.{ext}" for part in ("",".test")]
files=["AGENTS.md","package.json"]+[f for i in range(4) for f in paths(i)]
identity=["-c","user.name=Worker","-c","user.email=worker@localhost"]

def run(cwd,*args,env=None,data=None,bad=False):
    result=sp.run(args,cwd=cwd,env=env,input=data,stdout=sp.PIPE,stderr=sp.PIPE,timeout=75)
    if (not bad and result.returncode) or (bad and result.returncode!=1):
        raise AssertionError((args,result.returncode,result.stdout[-1200:],result.stderr[-1200:]))
    return result.stdout+result.stderr if bad else result.stdout

def replace(f,before,after):
    original=f.read_text()
    assert original.count(before)==1,(f,before)
    f.write_text(original.replace(before,after))

def edits(i,root):
    module,test=(root/name for name in paths(i))
    if i==0:
        replace(test,'with self.assertRaises(ValueError):\n            self.stage()\n        self.assertFalse(self.destination.exists())\n\n    def test_bounds',
                     'with self.assertRaisesRegex(ValueError, "main[.]cjs"):\n            self.stage()\n        self.assertFalse(self.destination.exists())\n\n    def test_bounds')
        return '"Preview bundle is missing required entry points"', '"Missing entry points: " + ", ".join(sorted(REQUIRED_FILES - files))'
    with test.open("a") as tests:
        tests.write(["", """
test("invalid versions show the accepted format", () => {
  assert.throws(() => stableVersion("1.2"), /expected x.y.z/);
});
""","""
test("unrecognized channels give the supported alternatives", async () => {
  await assert.rejects(assertReleaseSource({releaseChannel: "canary"}), /stable, nightly, preview/);
});
""","""
test("result errors include the supplied schema version", () => {
  assert.throws(() => validateResult({...result(), schemaVersion: 4}), /received 4/);
});
"""][i])
    return [None,
        ('Invalid release version: ${raw}', 'Invalid release version: ${raw}, expected x.y.z'),
        ('Unsupported release channel: ${releaseChannel}', 'Unsupported release channel: ${releaseChannel}. Choose stable, nightly, preview'),
        ('"result.schemaVersion must be 1"', '`result.schemaVersion must be 1, received ${value.schemaVersion}`')][i]

def testcmd(i):
    return ("python3 -B " if i==0 else "node --test --test-reporter=tap ")+paths(i)[1]

def worker(worker_dir,i):
    module,test=paths(i)
    assert run(worker_dir,"git","status","--porcelain")==b""
    before,after=edits(i,worker_dir)
    red=run(worker_dir,*testcmd(i).split(),bad=True)
    assert (b"FAILED (failures=1)" if i==0 else b"fail 1") in red,red[-300:]
    replace(worker_dir/module,before,after)
    change=run(worker_dir,"agent-check","--files",module,test,"--",testcmd(i))
    assert change.startswith(b"diff --git ")
    return change

def seed(owner,work,method,patch):
    seed=work/"seed"
    if method=="bundle":
        data=run(owner,"bundle",*files)
        (work/"selected.bundle").write_bytes(data)
        run(work,"git","clone","-q","selected.bundle","seed")
        return len(data)
    seed.mkdir()
    if method=="filtered":
        options={**os.environ,"GIT_TRACE_PACKFILE":str(work/"fetched")}
        run(work,"git","clone","-q","--depth=1","--no-checkout","--filter=blob:none",owner.as_uri(),"fetched-repo",env=options)
        fetch=work/"fetched-repo"
        run(fetch,"git","checkout","HEAD","--",*files,env=options)
        for f in files:
            (seed/f).parent.mkdir(exist_ok=True,parents=True)
            shutil.copy2(fetch/f,seed/f)
        size=(work/"fetched").stat().st_size+len(patch)
        assert size>100000
    elif method=="archive":
        data=run(owner,"git","archive","--format=tar.gz","HEAD","--",*files)
        run(seed,"tar","xzf","-",data=data)
        size=len(data)+len(patch)
    else:
        assert method=="tar"
        data=run(owner,"tar","czf","-","--",*files)
        run(seed,"tar","xzf","-",data=data)
        size=len(data)
    run(seed,"git","init","-q","-b","main")
    if method!="tar":
        run(seed,"git","apply","-",data=patch)
    run(seed,"git","add","-f","--",".")
    run(seed,"git",*identity,"commit","-qm","Working copy")
    return size

def integration(owner,inputs,jobs,where):
    opts={**os.environ,"GIT_TRACE2_EVENT":str(where/"trace")}
    output=run(owner,"agent-check","--scope",scripts,"--combine",*inputs,"--","-j",str(jobs),*[testcmd(i) for i in range(4)],env=opts)
    commands={}
    for row in (where/"trace").read_text().splitlines():
        event=json.loads(row)
        if event["event"]=="cmd_name":
            commands[event["sid"]]=event["name"]
        elif event["event"]=="exit":
            verb=commands.get(event["sid"],"other")
            duration=round(event["t_abs"]*1000,1)
            if duration>=3: print(verb,duration,file=sys.stderr)
        elif event["event"]=="region_leave" and event.get("t_rel",0)>0.2:
            print("phase",event.get("category"),event.get("label"),event["t_rel"],file=sys.stderr)
    return output

def batch(owner,where,method,trial,jobs):
    work=Path(where)
    t0=clock()
    original=run(owner,"git","diff","--binary","HEAD","--",*files)
    assert original
    sent=seed(owner,work,method,original)
    ready=clock()
    base=work/"seed"
    assert set(run(base,"git","ls-files").decode().splitlines())==set(files)
    for f in files:
        assert (base/f).read_bytes()==(owner/f).read_bytes()
    assert not (base/"local-only").exists()
    def assign(i):
        run(work,"cp","-a","--reflink=auto","seed","edit"+str(i))
        return worker(work/("edit"+str(i)),i)
    with ThreadPoolExecutor(jobs) as pool:
        edits=list(pool.map(assign,range(4)))
    back=clock()
    # Compare patches against the owner's complete index, including the in-progress edits.
    changes=[original,*edits]
    inputs=[work/("input"+str(n)) for n in range(5)]
    for f,p in zip(inputs,changes):
        f.write_bytes(p)
    final=integration(owner,inputs,jobs,work)
    assert final.count(b"diff --git ")==8 and b"+MAX_ENTRIES = 40_000" in final
    done=clock()
    print(json.dumps(dict(trial=trial,method=method,jobs=jobs,sent=sent,returned=sum(map(len,edits)),
        seed_ms=round((ready-t0)*1000),work_ms=round((back-ready)*1000),check_ms=round((done-back)*1000),
        total_ms=round((done-t0)*1000),sha256=hashlib.sha256(final).hexdigest())),flush=True)

def main(repo,repeat,jobs,methods):
    with tempfile.TemporaryDirectory() as d:
        top=Path(d)
        owner=top/"owner"
        run(top,"git","clone","-q","-n","--shared",repo.resolve(),owner)
        run(owner,"git","sparse-checkout","set","--cone",scripts)
        run(owner,"git","checkout","-q","--detach","HEAD")
        run(owner,"git","config","uploadpack.allowFilter","true")
        for p in (repo,owner):
            print("shallow",run(p,"git","rev-parse","--is-shallow-repository").strip(),file=sys.stderr)
            print(run(p,"git","count-objects","-v").decode().partition("alternate:")[0],file=sys.stderr)
        (owner/"local-only").write_text("unrelated working file")
        module=owner/paths(0)[0]
        replace(module,"MAX_ENTRIES = 50_000","MAX_ENTRIES = 45_000")
        run(owner,"git","add",paths(0)[0])
        replace(module,"MAX_ENTRIES = 45_000","MAX_ENTRIES = 40_000")
        status=run(owner,"git","status","--porcelain")
        for trial in range(repeat):
            for method in methods[trial%len(methods):]+methods[:trial%len(methods)]:
                with tempfile.TemporaryDirectory(dir=d) as output:
                    batch(owner,output,method,trial,jobs)
                assert run(owner,"git","status","--porcelain")==status

if __name__=="__main__":
    main(Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4:])
