"""Measure T3 Code with an independently scheduled, fully checked background build."""
from pathlib import Path
import json, os, resource, statistics, subprocess, sys, time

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
    assert weight == (10 if name.startswith("equal") else 100)
    times = []
    used = cpu()
    start = clock()
    (work / "running").touch()
    while not (work / "done").exists():
        now = clock()
        if now - start > 380:
            raise RuntimeError("driver timeout")
        for cmd in (["make", "clean"], ["make", "-j4"], ["make","test"]):
            log = subprocess.check_output(cmd, stdin=subprocess.DEVNULL, timeout=60)
        assert log.count(b"test OK") == 3
        times.append(round(clock()-now,5))
    assert times
    elapsed = clock()-start
    result = dict(weight=weight, verified=len(times)*3, builds=len(times), wall=round(elapsed,3),
                  per_min=round(len(times)*60/elapsed,3), cpu=round(cpu()-used,3),
                  median=round(statistics.median(times),4), seconds=times, peak=int(read(service,"memory.peak")))
    (work / "load.json").write_text(json.dumps(result))


def trial(out, name):
    home = Path(os.environ["RUNNER_TEMP"]) / name
    home.mkdir()
    worker = None
    if not name.startswith("idle"):
        settings = ["-p","CPUWeight=10"] if name.startswith("equal") else []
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
        "--only","startup,firstWord,pipeline,working","--out",str(sample)]
    print("Starting",name,flush=True)
    observed=0
    start=clock()
    try:
        server = subprocess.Popen(args, stdin=subprocess.DEVNULL)
        while server.poll() is None:
            observed += int(read(app / "app-t3code.slice","cpu.weight") == "10" and
                            read(app / (unit+".scope"),"cpu.weight") == "1000")
            if clock()-start>358:
                raise RuntimeError("server timeout")
            time.sleep(0.5)
        if server.returncode:
            raise RuntimeError(("server",server.returncode))
    finally:
        (home/"done").touch()
        if worker and worker.wait(timeout=75):
            raise RuntimeError("background check failed")
    detail=json.loads(sample.read_text())
    row=detail["runs"][0]
    assert observed and detail["meta"]["agentScope"]
    result=dict(name=name,samples_with_weights=observed,ready=row["startup"]["readyMs"],
                turn_ms=row["pipeline"]["msPerTurn"],
                rate=[row["working"]["active"][i]["turnsPerMin"] for i in ("5","20")])
    if worker:
        result["background"]=json.loads((home/"load.json").read_text())
    with (out/"pressure.jsonl").open("a") as fp:
        print(json.dumps(result),file=fp)
    print(name,result["rate"],result.get("background",{}).get("per_min"),flush=True)


if len(sys.argv)>1:
    load(Path(sys.argv[2]),sys.argv[1])
else:
    out=Path(os.environ["RUNNER_TEMP"])/"measurements"
    out.mkdir()
    subprocess.run(["./configure"],cwd="zlib",check=True)
    for name in ["idle1","default1","equal1","equal2","default2","idle2"]:
        trial(out,name)
