"""Check four independent commands under a cgroup CPU quota."""
import hashlib, itertools, json, os, subprocess, sys, tarfile, time
from pathlib import Path
from xml.etree import ElementTree as ET

root=Path(__file__).resolve().parents[1]
flask=root/"flask"
runs=root/"work"
profile=["basic","blueprints","templating","helpers"]
expect={"suites":(252,"8913d48e3e5196aecd8d6d0ca7cf5612619d2cf336368e683d7f630a443352d1"),
        "mixed":(130,"8deafdffc6bfb010e732a1c7cff36b53b88fedab9c24f23aaac3dad75609ee77")}


def cpu(group):
    return {k:int(v) for k,v in (s.split() for s in (group/"cpu.stat").read_text().splitlines())}


def run(workload,quota,workers,trial,depth="direct"):
    group=Path("/sys/fs/cgroup") / Path("/proc/self/cgroup").read_text().strip().split("::")[1].lstrip("/")
    q,period=map(int,(group/"cpu.max").read_text().split())
    assert round(q*100/period)==quota
    if depth=="nested":
        inner=group/"builder"
        inner.mkdir()
        (inner/"cgroup.procs").write_text(str(os.getpid()))
        (group/"cgroup.subtree_control").write_text("+cpu")
        assert (inner/"cpu.max").read_text().startswith("max ")
    count=int(subprocess.check_output(["nproc"]))
    automatic=workers in ("current","old")
    if automatic:
        cap=int(subprocess.check_output([root/"current/bin/agent-capacity","jobs"]))
        assert cap==min(count,(quota+99)//100),(count,quota,cap)
        command=[root/("tool" if workers=="old" else "current")/"bin/agent-check"]
    else:
        command=[root/"tool/bin/agent-check","-j",str(workers)]
    suites=profile if workload=="suites" else ["basic"]
    checks=["python -B -m pytest -q -p no:cacheprovider tests/test_"+s+".py --junitxml=../work/"+s+".xml" for s in suites]
    if workload=="mixed":
        checks.extend(["python -m compileall -q -f src", "git fsck --no-reflogs --no-progress",
                       "git archive --format=tar.gz --output=../work/src.tar.gz HEAD"])
    for f in runs.glob("*"):
        f.unlink()
    env={"PATH":str(root/"env/bin")+":/usr/bin:/bin","HOME":str(runs),"LANG":"C.UTF-8","PYTHONPATH":"src",
         "PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null"}
    start_cpu=cpu(group)
    start=time.monotonic()
    p=subprocess.run([*command,*checks],
                     cwd=flask,env=env,capture_output=True,text=True,timeout=50)
    wall=time.monotonic()-start
    end_cpu=cpu(group)
    peak=int((group/"memory.peak").read_text())
    if p.returncode or sorted(p.stdout.splitlines())!=["PASS 1","PASS 2","PASS 3","PASS 4"]:
        print((p.stderr+p.stdout)[-1200:],file=sys.stderr)
        raise RuntimeError("check failed")
    tests=[node for s in suites for node in ET.parse(runs/(s+".xml")).findall(".//testcase")]
    assert not any(len(t) for t in tests)
    names="\n".join(sorted(t.get("classname")+"."+t.get("name") for t in tests))
    assert (len(tests),hashlib.sha256(names.encode()).hexdigest())==expect[workload]
    if workload=="mixed":
        with tarfile.open(runs/"src.tar.gz") as t:
            assert t.extractfile("src/flask/app.py").read()==(flask/"src/flask/app.py").read_bytes()
        assert list((flask/"src/flask/__pycache__").glob("app.*.pyc"))
    extra=dict(depth=depth,cap=cap) if automatic else {}
    print(json.dumps(dict(workload=workload,quota=quota,workers=workers,trial=trial,nproc=count,**extra,
        wall=round(wall,5),cpu=round((end_cpu["usage_usec"]-start_cpu["usage_usec"])/1e6,5),
        throttled=end_cpu["nr_throttled"]-start_cpu["nr_throttled"],peak_bytes=peak,passed=len(tests),
        verified=True)),flush=True)


if sys.argv[1]=="schedule":
    for i,order in enumerate(itertools.permutations([1,2,4])):
        quotas=[100,150,200,400]
        for q in quotas[i%4:]+quotas[:i%4]:
            for workload in (["mixed","suites"] if i%2 else ["suites","mixed"]):
                for n in order:
                    print(workload,q,n,i)
elif sys.argv[1]=="automatic":
    for i in range(4):
        quotas=[100,150,200,400]
        for q in quotas[i:]+quotas[:i]:
            for depth in ["direct","nested"]:
                for workload in (["mixed","suites"] if i%2 else ["suites","mixed"]):
                    for worker in (["old","current"] if (i+(depth=="direct"))%2 else ["current","old"]):
                        print(workload,q,worker,i,depth)
elif len(sys.argv)==6:
    run(sys.argv[1],int(sys.argv[2]),sys.argv[3],int(sys.argv[4]),sys.argv[5])
else:
    run(sys.argv[1],*map(int,sys.argv[2:]))
