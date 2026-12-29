"""Measure T3 Code with an independently scheduled, fully checked background build."""
from pathlib import Path
import json, os, resource, statistics, subprocess, sys, time, re

fixed = os.environ.get("FIXED") == "1"
def policy(name):
    return (10 if name.startswith("equal") else 1 if name.startswith("low") else 100,
            2 if name.startswith("half") else 4)

clock = time.monotonic
group = subprocess.check_output(["systemctl", "--user", "show", "app.slice", "-p", "ControlGroup", "--value"], text=True).strip()
assert group.endswith("/app.slice")
app = Path("/sys/fs/cgroup") / group.lstrip("/")


def read(group, name):
    try:
        return (group / name).read_text().strip()
    except FileNotFoundError:
        return ""


def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def load(work, name):
    service = app / f"od-{name}.service"
    weight = int(read(service, "cpu.weight"))
    expected, jobs = policy(name)
    assert weight == expected
    times = []
    used = cpu()
    start = clock()
    (work / "running").touch()
    while len(times)<24 if fixed else not (work/"done").exists():
        now = clock()
        if now - start > 380:
            raise RuntimeError("driver timeout")
        for cmd in (["make", "clean"], ["make", f"-j{jobs}"], ["make","test"]):
            log = subprocess.check_output(cmd, stdin=subprocess.DEVNULL, timeout=60)
        assert log.count(b"test OK") == 3
        times.append(round(clock()-now,5))
    assert times
    elapsed = clock()-start
    result = dict(weight=weight, jobs=jobs, verified=len(times)*3, builds=len(times), wall=round(elapsed,3),
                  per_min=round(len(times)*60/elapsed,3), cpu=round(cpu()-used,3),
                  median=round(statistics.median(times),4), seconds=times, peak=int(read(service,"memory.peak")))
    (work / "load.json").write_text(json.dumps(result))


def trial(out, name):
    home = Path(os.environ["RUNNER_TEMP"]) / name
    home.mkdir()
    worker = None
    def app_cpu():
        return int(read(app,"cpu.stat").split()[1])
    used = app_cpu()
    launched = clock()
    if not name.startswith("idle"):
        settings = ["-p","CPUWeight="+str(policy(name)[0]), "--setenv=FIXED="+str(int(fixed))]
        worker = subprocess.Popen(["systemd-run","--user","--wait","--quiet","--collect","--pipe",
            "--unit=od-"+name, "-p","RuntimeMaxSec=410",*settings,"--working-directory="+str(Path("zlib").resolve()),
            "--","/usr/bin/python3","-B",str(Path(__file__).resolve()),name,str(home)],stdin=subprocess.DEVNULL)
        deadline=clock()+25
        while not (home / "running").exists():
            if worker.poll() is not None or clock()>deadline:
                raise RuntimeError("worker failed to start")
            time.sleep(0.1)
    sample = out / (name+".json")
    unit="od-reporter-"+name
    args = ["sudo","-n","systemd-run","--quiet","--wait","--pipe","--collect",
        "--uid="+str(os.getuid()),"--gid="+str(os.getgid()),"--working-directory="+os.getcwd(),
        "-p","PrivateNetwork=yes","-p","RuntimeMaxSec=340","--","/usr/bin/env","-i","LANG=C.UTF-8",
        "HOME="+str(home),"USER="+os.environ["USER"],"PATH="+os.environ["REPORT_PATH"],
        "XDG_RUNTIME_DIR="+os.environ["XDG_RUNTIME_DIR"],
        "DBUS_SESSION_BUS_ADDRESS="+os.environ["DBUS_SESSION_BUS_ADDRESS"],
        "systemd-run","--user","--scope","--quiet","--collect","--slice=app.slice","--unit="+unit,
        "-p","CPUWeight=1000","-p","IOWeight=1000","--",
        "node","scripts/metrics/server/server-metrics.ts","run","--quick",
        "--only", "working" if fixed else "startup,firstWord,pipeline,working","--out",str(sample)]
    print("Starting",name,flush=True)
    peak=0
    observed=0
    start=clock()
    try:
        log=home/"reporter.log"
        with log.open("wb") as stream:
            server = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=stream)
        while server.poll() is None:
            observed += int(read(app / "app-t3code.slice","cpu.weight") == "10" and
                            read(app / (unit+".scope"),"cpu.weight") == "1000")
            if clock()-start>358:
                raise RuntimeError("server timeout")
            peak=max(peak,int(read(app,"memory.current")))
            time.sleep(0.2 if fixed else 0.5)
        server_wall=clock()-launched
        if server.returncode:
            print(log.read_text()[-1500:],file=sys.stderr)
            raise RuntimeError(("server",server.returncode))
    finally:
        (home/"done").touch()
        if worker and worker.wait(timeout=300 if fixed else 75):
            raise RuntimeError("background check failed")
    batch=clock()-launched
    total_cpu=(app_cpu()-used)/1e6
    detail=json.loads(sample.read_text())
    row=detail["runs"][0]
    assert observed and detail["meta"]["agentScope"]
    result=dict(name=name,samples_with_weights=observed,
                rate=[row["working"]["active"][i]["turnsPerMin"] for i in ("5","20")])
    if fixed:
        done=re.findall(r"VERIFIED (\d+) (\d+) ([.\d]+)",log.read_text())
        assert [p[:2] for p in done]==[("5","20"),("20","80")],done
        result["duplicate_offers"]=log.read_text().count("MULTIPLE bench-run-")
        result.update(edit_ms=[float(p[2]) for p in done],edits=100,
            batch_s=round(batch,3),server_s=round(server_wall,3),
            cpu_s=round(total_cpu,3),sampled_app_peak=peak)
    else:
        result.update(ready=row["startup"]["readyMs"],turn_ms=row["pipeline"]["msPerTurn"])
    if worker:
        result["background"]=json.loads((home/"load.json").read_text())
        if fixed: assert result["background"]["verified"]==72
    with (out/"pressure.jsonl").open("a") as fp:
        print(json.dumps(result),file=fp)
    print(name,result["rate"],result.get("background",{}).get("per_min"),flush=True)


if len(sys.argv)>1:
    load(Path(sys.argv[2]),sys.argv[1])
else:
    out=Path(os.environ["RUNNER_TEMP"])/"measurements"
    out.mkdir()
    subprocess.run(["./configure"],cwd="zlib",check=True)
    names=["default1","equal1","low1","half1","half2","low2","equal2","default2"] if fixed else [
        "idle1","default1","equal1","equal2","default2","idle2"]
    for name in names:
        trial(out,name)
