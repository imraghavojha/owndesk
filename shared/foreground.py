"""Foreground Codex calls and concurrent background builds share one CPU quota."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
import hashlib, json, os, shutil, subprocess as sp, sys, tempfile, time
import trial

here=Path(__file__).resolve().parents[1]
hook=here/"t3os/stick/root/usr/local/lib/t3os/agent-shell.sh"
suite=os.environ.get("SUITE")
slices = suite in ("slices","ordinary")
period = suite == "period"
shared = suite in ("mask","reserve")
services = slices or suite in ("services","period","reserve")
weight = 1 if slices or suite=="reserve" else 10
policies=["stock", "short" if period else "low" if suite=="reserve" else "equal" if services else "nice", "shared" if shared else "affinity", "both"]
if slices:policies=["stock","low","background"]
if services and sys.argv[1]!="plan":
    assert "app-t3code-agents.slice" in trial.scope.parts
    app = next(p for p in trial.scope.parents if p.name=="app.slice")
    assert (app/"app-t3code.slice/cpu.weight").read_text().strip()==("100" if suite=="ordinary" else "10")


def plan():
    if slices:
        for t,order in enumerate(("012","120","201","210","102","021")):
            for q in ([0,1,2] if t%2==0 else [2,1,0]):
                for trial in (t,t+6):
                    for i in order:
                        print(q,policies[int(i)],trial)
        return
    # Every position and immediate predecessor appears once.
    for t,order in enumerate(("0132","1203","2310","3021")):
        for q in ([1,2,4] if t%2==0 else [4,2,1]):
            for i in order:
                print(q,policies[int(i)],t)


def stat():
    return dict((k,int(v)) for k,v in (s.split() for s in ((app.parent if slices else app if services else trial.scope)/"cpu.stat").read_text().splitlines()))


def service(tree,cmd,setting):
    equal=setting in ("equal","low","both")
    background=setting=="background"
    runner = here/("background" if background else "equal" if equal else "focused")/"bin/owndesk-job"
    name = "build"+tree.name
    def job(verb,*args):
        return sp.check_output([runner,verb,name,*args],stdin=sp.DEVNULL,cwd=tree,timeout=160)
    # The background slice has a weight of its own. Its individual children
    # need not have the CPU controller enabled.
    prop="../cpu.weight" if background else "cpu.weight"
    job("start","--","bash","-ec",'cat /proc/self/cgroup > group; cat "/sys/fs/cgroup$(cut -d: -f3 group)/$0" > weight; exec "$@"',prop,*cmd)
    try:
        try:
            result=job("status","--wait","145")
        except sp.CalledProcessError as exc:
            print(exc.output,job("logs")[-500:],file=sys.stderr)
            raise
        assert b"Result=success" in result and b"ExecMainStatus=0" in result
        unit=(app.parent/"background.slice" if background else app)/("owndesk-job-"+name+".service")
        assert (tree/"group").read_text().strip()=="0::/"+str(unit.relative_to("/sys/fs/cgroup"))
        assert int((tree/"weight").read_text())==(30 if background else weight if equal else 100)
        return job("logs")
    finally:
        job("clean")


def make(tree,prefix,jobs,start,setting):
    cmd=[*prefix,"make","-s",f"-j{jobs}","test","test64"]
    out=service(tree,cmd,setting) if services else sp.check_output(cmd,cwd=tree,stdin=sp.DEVNULL,timeout=150)
    assert out.count(b"test OK")==3
    archive=(tree/"libz.a").read_bytes()
    zipped=sp.check_output([tree/"minigzip"],input=archive,cwd=tree,timeout=10)
    assert sp.check_output([tree/"minigzip","-d"],input=zipped,cwd=tree,timeout=10)==archive
    return dict(wall_s=round(time.monotonic()-start,4),sha256=hashlib.sha256(archive).hexdigest())


def run(root,quota,mode,t):
    jobs=int(sp.check_output([here/"focused/bin/agent-capacity","jobs"]))
    assert (quota==jobs or (slices and quota==0)) and mode in policies
    pause=.75 if slices and t>=6 else 0
    if period:
        interval = 20000 if mode in ("short","both") else 100000
        assert (app/"cpu.max").read_text().split() == [str(quota*interval),str(interval)]
    available=sorted(os.sched_getaffinity(0))
    assert len(available)>=jobs
    prefix=[]
    if shared and mode in ("shared","both"):
        os.sched_setaffinity(0,available[:jobs])
        assert len(os.sched_getaffinity(0))==jobs
    if mode in ("affinity","shared","both"):
        prefix+=["taskset","-c",",".join(map(str,available[:jobs]))]
    if not services and mode in ("nice","both"):
        prefix+=["nice","-n","10"]
    dirs=[root/"a",root/"b"]
    for tree in dirs:
        shutil.copytree(here/"zlib",tree,ignore=shutil.ignore_patterns(".git"))
        sp.run(["./configure"],cwd=tree,stdout=sp.DEVNULL,stdin=sp.DEVNULL,check=True,timeout=30)
    with ThreadPoolExecutor(2) as pool:
        cpu=stat()
        start=time.monotonic()
        futures=[pool.submit(make,path,prefix,jobs,start,"stock" if period else mode) for path in dirs]
        details=[]
        for task in (["coding","analysis"] if t%2==0 else ["analysis","coding"]):
            home=root/task
            home.mkdir()
            opts=SimpleNamespace(task=task,agents=2,profile="t3os",seed=7000+t*100+quota*10,group=False,pause=pause,
                    sandbox="workspace-write" if task=="coding" else "read-only")
            # Both builders share the measured cgroup. The usual client sampler waits for an empty group.
            result=trial.cohort(home,hook,opts,cpu=lambda: trial.sample()[0])
            turns=result["turns"]
            calls=[c for turn in turns for s in turn["sessions"] for c in s["calls"]]
            assert len(calls)==24 and all(c["ok"] for c in calls)
            details.append(dict(task=task,wall_ms=result["wall_ms"],turn_ms=result["turn_ms"],
                   calls=[c["ms"] for c in calls],turns=[r["wall_ms"] for r in turns]))
        foreground=time.monotonic()-start
        builds=[f.result() for f in futures]
        elapsed=time.monotonic()-start
        after=stat()
    assert builds[0]["sha256"]==builds[1]["sha256"]
    print(json.dumps(dict(trial=t,quota=quota,mode=mode,pause=pause,jobs=jobs,period_us=interval if period else None,available=len(available),foreground_s=round(foreground,4),
          wall_s=round(elapsed,4),cpu_s=(after["usage_usec"]-cpu["usage_usec"])/1e6,
          throttled=after["nr_throttled"]-cpu["nr_throttled"],builds=builds,sessions=details)),flush=True)

if sys.argv[1]=="plan":
    plan()
else:
    assert hashlib.sha256(hook.read_bytes()).hexdigest()==trial.replay.HOOK_SHA256
    with tempfile.TemporaryDirectory(dir=Path.home()) as temp:
        run(Path(temp),int(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
