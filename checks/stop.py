"""Compare stopping queued checks after a failure, using the four check fixtures."""
import json
import os
import random
import resource
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

cases = ["pallets__flask-5014","pytest-dev__pytest-10051","django__django-16819","django__django-16901"]
checks = Path(sys.argv[1]).resolve()
checker = str(Path(sys.argv[2]).resolve())

def cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime

def step(trial, order, failing, mode):
    with tempfile.TemporaryDirectory() as temp:
        commands = [shlex.join(["bash",str(checks / ("run%d-%d" % (i, i == failing)))]) for i in order]
        arg = [checker, "-j", "2"]
        if mode == "stop":
            arg.insert(1 if trial%2 else 3, "-x")
        t0, cpu0 = time.perf_counter(), cpu()
        result = subprocess.run([*arg,*commands], capture_output=True, text=True,
                                env=dict(os.environ,TMPDIR=temp),cwd=temp,timeout=90)
        wall, used = round(time.perf_counter()-t0,4), round(cpu()-cpu0,4)
        assert result.returncode == int(failing >= 0), (mode, failing, result)
        completed = []
        for pos,i in enumerate(order,1):
            state = Path(temp,f"status{i}")
            if not state.exists():
                assert mode == "stop" and failing >= 0
                continue
            status=int(state.read_text().split()[-1])
            assert status == int(i == failing)
            assert (f"FAIL {pos} (exit 1," if status else f"PASS {pos}") in result.stdout, result
            completed.append(i)
        assert list(order[:len(completed)]) == completed
        if failing >= 0:
            assert failing in completed
            label=json.loads((checks.parent/cases[failing]/"evaluation.json").read_text())["FAIL_TO_PASS"][0]
            assert label.split(" ")[0].split("::")[-1] in result.stdout, result.stdout[-1024:]
        if len(completed)<4:
            assert f"SKIP {4-len(completed)} queued" in result.stdout
        print(json.dumps(dict(trial=trial,mode=mode,order=order,failed=failing,count=len(completed),
                              wall_s=wall,cpu_s=used,output_bytes=len(result.stdout.encode()))),flush=True)

rng=random.Random(531)
for trial in range(16):
    # Rotate the failing suite through each possible position.
    pos = trial % 4
    who = (trial//4+pos) % 4
    order = [i for i in range(4) if i!=who]
    rng.shuffle(order)
    order.insert(pos,who)
    for failing in (order[trial%4], -1):
        for mode in (["all","stop"] if (trial//4+trial)%2 else ["stop","all"]):
            step(trial,order,failing,mode)
