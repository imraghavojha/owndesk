"""All CPU counters include short-lived children and the replay client."""
import json
import os
from pathlib import Path
import socket
import time

UID = os.getuid()
SLICE = Path(f"/sys/fs/cgroup/user.slice/user-{UID}.slice")
HOME = Path.home()
now = time.monotonic


def milliseconds(t):
    return round((now() - t) * 1000, 3)


def require(value, reason):
    if not value:
        raise Failure(reason)


class Failure(Exception):
    pass


def limits(arm):
    scope = Path("/proc/self/cgroup").read_text().strip()
    require(f"/user@{UID}.service/" in scope and scope.endswith(".scope"), "uninherited-scope")
    require(HOME == Path("/home/lab" + arm) and UID >= 1000, "test-user")
    values = {k: (SLICE / k).read_text().strip() for k in
              ("cpu.max", "memory.max", "memory.swap.max", "cpuset.cpus.effective")}
    quota, period = map(int, values["cpu.max"].split())
    require(quota == 2 * period and len(os.sched_getaffinity(0)) == 2, "cpu-limit")
    require(int(values["memory.max"]) == 6 << 30 and values["memory.swap.max"] == "0", "memory-limit")
    values["delegated_scope"] = True
    return values


def counters():
    result = {}
    for key in ("cpu.stat", "memory.events"):
        for line in (SLICE / key).read_text().splitlines():
            name, value = line.split()
            if name in ("usage_usec", "nr_throttled", "throttled_usec", "oom_kill", "high"):
                result[name] = int(value)
    return result


def spent(before):
    return {name: n - before[name] for name, n in counters().items()}


def snapshot():
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(8)
        client.connect(f"/run/paired-{UID}.sock")
        with client.makefile("rb") as stream:
            return json.load(stream)
