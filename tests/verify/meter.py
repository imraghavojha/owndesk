"""Measure a matched workload. Include the MCP fronts, worker children and shared user services."""
from collections import Counter
import json
import os
import re
from pathlib import Path
import socket
import time

from lab import require
from runtime import RUN, STATE, DATA, argv, pids, token

UID = os.getuid()
SLICE = Path(f"/sys/fs/cgroup/user.slice/user-{UID}.slice")
DRIVER = Path("/sys/fs/cgroup" + Path("/proc/self/cgroup").read_text().strip().split("::")[1])
TICKS = os.sysconf("SC_CLK_TCK")
OWN = {"front", "worker", "launcher", "session", "clipboard"}
APPS = {"chrome", "native"}


def fields(path):
    return {k: int(v) for k, v in (line.split()[:2] for line in path.read_text().splitlines())}


def memory():
    info = fields(Path("/proc/meminfo"))
    psi = Path("/proc/pressure/memory").read_text().splitlines()
    return {"available_kib": info["MemAvailable:"], "swap_free_kib": info["SwapFree:"],
            "some_us": int(psi[0].split("total=")[-1]), "full_us": int(psi[1].split("total=")[-1])}


def contention():
    # Cgroup deltas let us distinguish storage and runnable-queue
    # stalls from actual task CPU time. Never collect paths or commands.
    stats = fields(SLICE / "memory.stat")
    data = {"major_faults": stats["pgmajfault"]}
    for resource in ("cpu", "memory", "io"):
        lines = (SLICE / (resource + ".pressure")).read_text().splitlines()
        for line in lines:
            kind = line.split()[0]
            data[resource + "_" + kind + "_us"] = int(line.rsplit("=", 1)[1])
    usage = fields(SLICE / "cpu.stat")
    for key in ("usage_usec", "throttled_usec", "nr_throttled"):
        data[key] = usage[key]
    return data


def slice_memory():
    stat = fields(SLICE / "memory.stat")
    return dict(current=int((SLICE / "memory.current").read_text()),
                anon=stat["anon"], file=stat["file"], kernel=stat["kernel"])


def cpu():
    # User slice includes short lived CLI helpers, the user manager and processes moving cgroups.
    # Exclude only this controller's own CPU, never MCP-side children.
    return fields(SLICE / "cpu.stat")["usage_usec"] / 1e6 - time.process_time()


def disk(threads):
    totals = Counter()
    for thread in threads:
        for label, path in (("data", DATA / token(thread)), ("state", STATE / token(thread)),
                            ("runtime", RUN / f"agent-desktop-{token(thread)}")):
            for root, dirs, files in os.walk(path):
                for name in ["", *files]:
                    try:
                        totals[label] += (Path(root) / name).lstat().st_blocks * 512
                    except FileNotFoundError:
                        continue
    return dict(totals)


def role(pid, args):
    comm = Path(f"/proc/{pid}/comm").read_text().strip()
    if any(s.endswith(("/mcp/server.py","/mcp/owndesk-mcp")) for s in args[:4]):
        return "front"
    if any(s.endswith("/mcp/worker.py") for s in args[:4]):
        return "worker"
    if any(s.endswith("/lib/apps.py") for s in args[:4]) or (args and Path(args[0]).name == "systemd-socket-activate"):
        return "launcher"
    if any(s.endswith("/lib/text.py") for s in args[:4]):
        return "clipboard"
    if comm.startswith("chrome") or any("/opt/google/chrome/" in s for s in args[:1]):
        return "chrome"
    if any(s.endswith("/probe.py") for s in args[:4]) or comm in ("galculator", "mousepad", "soffice.bin"):
        return "native"
    if comm in ("node", "MainThread") or any("playwright/driver/" in s for s in args[:3]):
        return "playwright"
    if "websockify" in " ".join(args[:3]):
        return "handoff"
    if "dbus" in comm:
        return "dbus"
    if any(s.endswith("/lib/session") for s in args[:4]):
        return "session"
    if comm.startswith("at-spi"):
        return "a11y"
    if comm in ("Xtigervnc", "xfce4-session", "xfdesktop", "xfce4-panel", "xfwm4", "xfsettingsd", "xfconfd", "Thunar"):
        return comm
    return "other"


def chrome_kind(args):
    # Some Linux processes flatten their argv into one space-delimited title.
    if args and "crashpad" in args[0].split(" ", 1)[0]:
        return "crashpad"
    match = re.search(r"(?:^| )--type=([a-z-]+)(?: |$)", " ".join(args))
    if not match:
        return "browser"
    kind = match[1]
    return kind if kind in ("gpu-process", "renderer", "utility", "zygote") else "other"


class Snapshot(dict):
    """Serialize aggregates only. Retain process identities in memory for accurate deltas."""
    def __init__(self, **values):
        super().__init__(values)
        self.tasks = {}
        self.waited = {}


def counters():
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(15)
        client.connect(f"/run/odverify-{UID}.sock")
        with client.makefile("rb") as stream:
            saved = json.load(stream)
    require(not saved.get("unreadable"), "PSS unavailable")
    return saved


def snapshot(threads, groups):
    saved = counters()
    rows = {int(k): v for k, v in saved["rows"].items()}
    where = {pid: i for i, g in enumerate(groups) for pid in pids(g)}
    harness = pids(DRIVER)
    for i, thread in enumerate(threads):
        listener = groups[i].parent / f"agent-desktop-handoff@{token(thread)}.service"
        if listener.exists():
            where.update({pid: i for pid in pids(listener)})
    roles, chrome = {}, {}
    for pid in rows:
        try:
            args = argv(pid)
            roles[pid] = role(pid, args)
            if roles[pid] == "chrome":
                chrome[pid] = chrome_kind(args)
        except (FileNotFoundError, ProcessLookupError):
            continue
    for pid, kind in roles.items():
        if kind == "worker":
            parent = rows[pid][0]
            require(roles.get(parent) == "front" and pid in where, "unaccounted MCP process")
            where[parent] = where[pid]
    totals = [Counter() for _ in threads]
    by_role, counts = Counter(), Counter()
    result = Snapshot(breakdown={}, pss_kib=by_role, processes=counts, desktops=totals, host=memory(),
                      vanished=saved.get("vanished", 0), slice_peak_bytes=saved["slice_peak_bytes"])
    for pid, kind in roles.items():
        _, born, pss, child_ticks, tasks, portions = rows[pid]
        if pid in where:
            totals[where[pid]][kind] += pss
        else:
            # Check placement before excluding the test driver. An escaped
            # browser helper in its cgroup would otherwise be free.
            require(kind not in OWN | APPS | {"playwright", "Xtigervnc"}, "escaped workload process")
            if pid in harness:
                continue
            kind = "shared"
        label = "chrome." + chrome[pid] if kind == "chrome" else kind
        detail = result["breakdown"].setdefault(label, Counter())
        detail.update(portions)
        detail.update(count=1, kib=pss)
        by_role[kind] += pss
        counts[kind] += 1
        for tid, (created, ns, dispatches) in tasks.items():
            result.tasks[(pid, born, tid, created, kind)] = ns, dispatches
        if kind in OWN:
            result.waited[(pid, born, kind)] = child_ticks
    return result


def difference(after, before):
    return {k: after.get(k, 0) - before.get(k, 0) for k in set(before) | set(after)}


def interval(before, after, whole, seconds):
    # A Chrome thread can disappear during either window. Subtracting role totals
    # would erase its whole lifetime and could produce negative CPU or schedules.
    runtimes, switches = Counter(), Counter()
    for key, (ns, count) in after.tasks.items():
        prior_ns, prior_count = before.tasks.get(key, (0, 0))
        require(ns >= prior_ns and count >= prior_count, "non-monotonic task counters")
        runtimes[key[-1]] += ns - prior_ns
        switches[key[-1]] += count - prior_count
    waited = sum(ticks - before.waited.get(key, 0) for key, ticks in after.waited.items())
    live = {k: v / 1e9 for k, v in runtimes.items()}
    direct = sum(live.get(k, 0) for k in OWN)
    app = sum(live.get(k, 0) for k in APPS)
    return dict(seconds=seconds, cpu_s=whole, direct_cpu_s=direct + waited / TICKS, app_cpu_s=app,
                direct_live_s=direct, waited_ticks=waited, live_cpu_s=live, schedules=switches,
                exited_threads=len(before.tasks.keys() - after.tasks.keys()),
                host_change=difference(after["host"], before["host"]))


def service(group):
    return dict(peak_bytes=int((group / "memory.peak").read_text()),
                current_bytes=int((group / "memory.current").read_text()),
                cpu_us=fields(group / "cpu.stat")["usage_usec"],
                events=fields(group / "memory.events"))
