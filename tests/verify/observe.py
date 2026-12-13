"""One CI measurement process outside the measured user slice, only for the duration of verify.service.

Chrome's sandbox can deny the desktop user access to renderer smaps. The observer reads counters and
classifies processes only in the disposable user slice. No argv leaves the reader.
It accepts no paths, PIDs or commands from the client.
"""
from collections import Counter
import json
import os
from pathlib import Path
import pwd
import re
import socket
import subprocess
import sys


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
    line = " ".join(args)
    if kind == "renderer" and "--extension-process" in line:
        return "extension"
    if kind == "utility" and "network.mojom.NetworkService" in line:
        return "network"
    return kind if kind in ("gpu-process", "renderer", "utility", "zygote") else "other"


def read_process(pid, group):
    root = Path("/proc") / str(pid)
    # The path comes from the kernel's cgroup tree. Only read arguments
    # after confirming membership. Never send command lines to the client.
    expected = "0::" + (str(group).removeprefix("/sys/fs/cgroup") or "/")
    if (root / "cgroup").read_text().rstrip("\n") != expected:
        raise PermissionError("process changed cgroup")
    args = [os.fsdecode(arg) for arg in (root / "cmdline").read_bytes().split(b"\0") if arg]
    kind = role(pid, args)
    identity = (str(group), kind, chrome_kind(args) if kind == "chrome" else None)
    stat = (root / "stat").read_bytes().rsplit(b") ", 1)[1].split()
    if stat[0] in (b"Z", b"X"):
        return None
    memory = {line.split()[0]: int(line.split()[1]) for line in (root / "smaps_rollup").read_text().splitlines()
              if line.startswith(("Pss:", "Pss_Anon:", "Pss_File:", "Pss_Shmem:", "SwapPss:"))}
    pss = memory.pop("Pss:")
    memory["fds"] = len(os.listdir(root / "fd"))
    tasks = {}
    for task in (root / "task").iterdir():
        try:
            runtime, _, schedules = map(int, (task / "schedstat").read_text().split())
            born = (task / "stat").read_bytes().rsplit(b") ", 1)[1].split()[19]
            tasks[task.name] = [int(born), runtime, schedules]
        except (FileNotFoundError, ProcessLookupError):
            continue
    # schedstat covers live threads. cutime/cstime adds CPU of waited-for helpers.
    return identity, [int(stat[1]), int(stat[19]), pss, int(stat[13]) + int(stat[14]), tasks, memory]


def snapshot(group):
    counts = Counter()
    rows, identities = {}, {}
    for file in group.rglob("cgroup.procs"):
        try:
            members = file.read_text().split()
        except FileNotFoundError:
            continue
        for pid in members:
            try:
                if (sample := read_process(pid, file.parent)) is not None:
                    identities[pid], rows[pid] = sample
            except (FileNotFoundError, ProcessLookupError):
                counts["vanished"] += 1
            except (PermissionError, KeyError):
                counts["unreadable"] += 1
    return {"rows": rows, "identities": identities, **counts}


def take_peak(peak):
    # Recent v2 kernels support a separate peak reset for each open file description.
    # This does not reset the service's own peak or affect other readers.
    try:
        peak.seek(0)
        value = int(peak.read())
        peak.seek(0)
        peak.write(b"1")
        return value
    except OSError:
        return None


def main():
    user = pwd.getpwnam("odverify")
    uid = user.pw_uid
    assert os.getuid() == 0 and uid >= 1000 and user.pw_dir == "/home/odverify"
    group = Path(f"/sys/fs/cgroup/user.slice/user-{uid}.slice")
    runtime = f"/run/user/{uid}"
    env = dict(HOME=user.pw_dir, USER=user.pw_name, PATH="/usr/bin:/bin", XDG_RUNTIME_DIR=runtime,
               DBUS_SESSION_BUS_ADDRESS=f"unix:path={runtime}/bus")
    path = Path(f"/run/odverify-{uid}.sock")
    os.umask(0o077)
    with socket.socket(socket.AF_UNIX) as listener, (group / "memory.peak").open("r+b", buffering=0) as peak:
        listener.bind(str(path))
        try:
            os.chown(path, uid, user.pw_gid)
            listener.listen(1)
            listener.settimeout(.5)
            with subprocess.Popen(["/usr/bin/systemctl", "--user", "start", "verify.service"],
                                  env=env, user=uid, group=user.pw_gid, extra_groups=[]) as client:
                while client.poll() is None:
                    try:
                        stream, _ = listener.accept()
                    except TimeoutError:
                        continue
                    with stream:
                        stream.settimeout(3)
                        counters = snapshot(group)
                        counters["slice_peak_bytes"] = take_peak(peak)
                        stream.sendall(json.dumps(counters).encode())
                return client.returncode
        finally:
            path.unlink()


if __name__ == "__main__":
    sys.exit(main())
