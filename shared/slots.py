"""Measure a shared GNU Make jobserver, compiler output and foreground tool calls."""
from pathlib import Path
from types import SimpleNamespace
import hashlib, json, shutil, subprocess as sp, sys, time
from xml.etree import ElementTree as ET
import trial

here=Path(__file__).resolve().parents[1]
hook=here/"t3os/stick/root/usr/local/lib/t3os/agent-shell.sh"
modes=["independent","shared","spare","queue"]
projects=["zlib","yaml","cjson","deflate"]
if sys.argv[1]=="plan":
    for t,order in enumerate(["0132","1203","2310","3021"]):
        for i in order:
            print(t,modes[int(i)])
    sys.exit()

t,mode=int(sys.argv[1]),sys.argv[2]
root=Path.home()
assert hashlib.sha256(hook.read_bytes()).hexdigest()==trial.replay.HOOK_SHA256
jobs=int(sp.check_output([here/"focused/bin/agent-capacity","jobs"]))
assert jobs>1 and mode in modes
out=root/"build"
out.mkdir()
order=projects[t:]+projects[:t]
for project in order:
    src=root/("src-"+project)
    shutil.copytree(here/project,src,ignore=shutil.ignore_patterns(".git"))
    flags={"deflate":["-DLIBDEFLATE_BUILD_TESTS=ON"],
           "cjson":["-DENABLE_CUSTOM_COMPILER_FLAGS=OFF"]}.get(project,[])
    sp.run(["cmake","-S",src,"-B",out/project,"-G","Unix Makefiles","-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
            "-DCMAKE_BUILD_TYPE=Release","-DBUILD_SHARED_LIBS=OFF",*flags],stdin=sp.DEVNULL,
            stdout=sp.DEVNULL,check=True,timeout=90)
targets=" ".join(order)
# A separate -j for each child makes it disregard the parent's jobserver.
flags=f"-j{jobs}" if mode in ("independent","queue") else ""
workers={"independent":len(order),"shared":jobs,"spare":jobs-1,"queue":1}[mode]
(out/"Makefile").write_text(f""".PHONY: all {targets}
all: {targets}
{targets}:
\t$(MAKE) -C $@ -s {flags} >$@.log 2>&1
\tctest --test-dir $@ --no-tests=error --output-on-failure --output-junit '$(CURDIR)/$@.xml' >>$@.log 2>&1
""")
cpu=trial.sample()[0]
start=time.monotonic()
with sp.Popen(["make","-s","-k",f"-j{workers}"],cwd=out,stdin=sp.DEVNULL,stdout=sp.DEVNULL) as build:
    sessions=[]
    for task in (["coding","analysis"] if t%2==0 else ["analysis","coding"]):
        home=root/task
        home.mkdir()
        opts=SimpleNamespace(task=task,agents=2,profile="t3os",seed=9700+t*10,group=False,
                            sandbox="workspace-write" if task=="coding" else "read-only")
        result=trial.cohort(home,hook,opts,cpu=lambda:trial.sample()[0])
        calls=[c for turn in result["turns"] for s in turn["sessions"] for c in s["calls"]]
        assert len(calls)==24 and all(c["ok"] for c in calls)
        sessions.append(dict(task=task,wall_ms=result["wall_ms"],calls=[c["ms"] for c in calls],
                             build_in_progress=build.poll() is None))
    foreground=time.monotonic()-start
    rc=build.wait(timeout=300)
wall=time.monotonic()-start
cpu=trial.sample()[0]-cpu
peak=int((trial.scope/"memory.peak").read_text())
tests={}
digests={}
for p in projects:
    log=(out/f"{p}.log").read_text(errors="replace")
    report=out/f"{p}.xml"
    if not report.is_file() or "jobserver unavailable" in log:
        print(p,log[-1050:],file=sys.stderr)
        raise RuntimeError("build or test failed")
    cases=ET.parse(report).findall(".//testcase")
    assert cases and all(c.find("failure") is None and c.find("error") is None for c in cases)
    tests[p]=sorted(c.attrib["name"] for c in cases if c.find("skipped") is None)
    libs=sorted((out/p).rglob("*.a"))
    assert libs and tests[p]
    for lib in libs:
        digests[str(lib.relative_to(out))]=hashlib.sha256(lib.read_bytes()).hexdigest()
assert rc==0
print(json.dumps(dict(trial=t,mode=mode,jobs=jobs,tests=tests,libraries=digests,sessions=sessions,
                      foreground_s=round(foreground,4),wall_s=round(wall,4),cpu_s=round(cpu,4),peak=peak)))
