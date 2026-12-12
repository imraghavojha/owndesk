"""Measure a matched workload. Include the MCP fronts, worker children and shared user services."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import socket
import time

from lab import require
from runtime import RUN, STATE, DATA, argv, pids, unit, token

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
    if any(s.endswith("/mcp/server.py") for s in args[:4]):
        return "front"
    if any(s.endswith("/mcp/worker.py") for s in args[:4]):
        return "worker"
    if any(s.endswith("/lib/apps.py") for s in args[:4]):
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


def snapshot(threads, groups):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(15)
        client.connect(f"/run/odverify-{UID}.sock")
        with client.makefile("rb") as stream:
            saved = json.load(stream)
    require(not saved.get("unreadable"), "PSS unavailable")
    rows = {int(k): v for k, v in saved["rows"].items()}
    where = {pid: i for i, g in enumerate(groups) for pid in pids(g)}
    harness = pids(DRIVER)
    for i, thread in enumerate(threads):
        listener = groups[i].parent / f"agent-desktop-handoff@{token(thread)}.service"
        if listener.exists():
            where.update({pid: i for pid in pids(listener)})
    roles = {}
    for pid in rows:
        try:
            roles[pid] = role(pid, argv(pid))
        except (FileNotFoundError, ProcessLookupError):
            continue
    for pid, kind in roles.items():
        if kind == "worker":
            parent = rows[pid][0]
            require(roles.get(parent) == "front" and pid in where, "unaccounted MCP process")
            where[parent] = where[pid]
    totals = [Counter() for _ in threads]
    by_role, counts, ticks, switches = (Counter() for _ in range(4))
    for pid, kind in roles.items():
        parent, born, pss, own_ticks, child_ticks, dispatches = rows[pid]
        if pid in where:
            totals[where[pid]][kind] += pss
        elif pid in harness and kind != "front":
            continue
        else:
            require(kind not in OWN | APPS | {"playwright", "Xtigervnc"}, "escaped workload process")
            kind = "shared"
        by_role[kind] += pss
        counts[kind] += 1
        ticks[kind] += own_ticks + (child_ticks if kind in ("worker", "front") else 0)
        switches[kind] += dispatches
    return dict(pss_kib=by_role, processes=counts, desktops=totals, ticks=ticks, schedules=switches,
                vanished=saved.get("vanished", 0), host=memory())


def difference(after, before):
    return {k: after.get(k, 0) - before.get(k, 0) for k in set(before) | set(after)}


def interval(before, after, whole, seconds):
    delta = difference(after["ticks"], before["ticks"])
    direct = sum(delta.get(k, 0) for k in OWN) / TICKS
    app = sum(delta.get(k, 0) for k in APPS) / TICKS
    return dict(seconds=seconds, cpu_s=whole, direct_cpu_s=direct, app_cpu_s=app,
                ticks=delta, schedules=difference(after["schedules"], before["schedules"]),
                host_change=difference(after["host"], before["host"]))


def service(group):
    return dict(peak_bytes=int((group / "memory.peak").read_text()),
                current_bytes=int((group / "memory.current").read_text()),
                cpu_us=fields(group / "cpu.stat")["usage_usec"],
                events=fields(group / "memory.events"))
