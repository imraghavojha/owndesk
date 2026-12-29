"""Time each implementation watching exactly the same running service."""
from concurrent.futures import ThreadPoolExecutor
import json, os, random, subprocess, sys, tempfile, time
from pathlib import Path

root = Path(sys.argv[1]).resolve()
programs = {x: str(root/x/"bin/owndesk-job") for x in ("baseline", "tail", "event")}
base = programs["baseline"]
rng = random.Random(17)


def observe(mode):
    start = time.monotonic_ns()
    with subprocess.Popen([programs[mode], "status", name, "--wait", str(limit)], stdout=subprocess.PIPE) as p:
        out = p.stdout.read().decode()
        _, status, usage = os.wait4(p.pid, 0)
        p.returncode = os.waitstatus_to_exitcode(status)
        end = time.monotonic_ns()
    state = dict(s.split("=", 1) for s in out.splitlines())
    assert p.returncode == expected and int(state["ExecMainStatus"]) == code, (mode, state, p.returncode)
    if expected == 124:
        assert state["SubState"] == "running"
    return dict(mode=mode, rc=expected, exit=code, elapsed_ms=round((end-start)/1e6,3),
                cpu_ms=round(1000*(usage.ru_utime+usage.ru_stime),3), switches=usage.ru_nvcsw, ended=end)


def run(*cmd):
    return subprocess.check_output(cmd, text=True, stderr=subprocess.PIPE).strip()


with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(3) as watchers:
    os.environ["XDG_STATE_HOME"] = tmp
    os.chdir(tmp)
    Path("input").write_bytes((b"def example(x):\n    return x + 1\n"*30000))
    for i in range(int(sys.argv[2])):
        name = f"timing-{os.getpid()}-{i}"
        case = ["pass","fail","signal","build","timeout"][i % 5]
        expected, code, limit = {"pass":(0,0,4),"fail":(1,7,4),"signal":(1,15,4),
                                  "build":(0,0,4),"timeout":(124,0,2)}[case]
        action = {"pass":"true","fail":"exit 7","signal":'kill -TERM "$$"',
                  "build":"gzip -c input | gzip -dc | cmp - input && echo verified","timeout":"exec sleep 6"}[case]
        delay = round(rng.uniform(.15, .95), 3)
        try:
            run(base,"start",name,"--","bash","-euo","pipefail","-c",f"sleep {delay}; {action}")
            modes = list(programs)
            rng.shuffle(modes)
            records = list(watchers.map(observe, modes))
            unit = f"owndesk-job-{name}.service"
            exit_us = int(run("systemctl","--user","show","-p","ExecMainExitTimestampMonotonic","--value",unit))
            assert bool(exit_us) == (expected != 124)
            if case == "build":
                assert run(base,"logs",name) == "verified"
            for row in records:
                end = row.pop("ended")
                row.update(case=case, trial=i, delay_s=delay, lag_ms=round((end/1000-exit_us)/1000,3) if exit_us else None)
                print(json.dumps(row), flush=True)
        finally:
            run(base,"clean",name)
