"""Privileged read-only PSS sampler for the disposable users, outside their slices.

The client can only request a snapshot of its whole slice. It supplies no
command, path or PID. Chrome's sandbox can make even same-user smaps unreadable.
"""
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import pwd
import re
import socket
import struct
import subprocess
import sys
import time


def role(root):
    args = (root / "cmdline").read_bytes().split(b"\0")[:12]
    name = (root / "comm").read_text().strip()
    if name.startswith("chrome"):
        # Chrome can rewrite argv as one long, space-separated title.
        match = re.search(rb"(?:^| )--type=([a-z-]+)", b" ".join(args))
        if match and match[1] in (b"gpu-process", b"utility", b"zygote", b"renderer"):
            return "chrome." + match[1].decode()
        return "chrome.other" if "crashpad" in name or match else "chrome.main"
    for arg in args[:5]:
        if arg.endswith((b"/mcp/owndesk-mcp", b"/desktop_mcp.py")):
            return "mcp"
        if arg.endswith(b"/mcp/worker.py"):
            return "worker"
        if arg.endswith(b"/t3os-space"):
            return "spaces"
        if arg.endswith((b"/lab/run.py", b"/lab/live.py")):
            return "harness"
        if b"/playwright/driver/" in arg:
            return "playwright"
    if name == "Xvnc" or args[0].split(b"/")[-1] in (b"Xtigervnc", b"Xvnc"):
        return "Xtigervnc"
    if name in {"Xtigervnc", "openbox", "tint2", "xfwm4", "xfdesktop", "xfce4-panel",
                "xfce4-session", "mousepad", "systemd", "dbus-daemon", "systemd-run"}:
        return name
    return "other"


def snapshot(group):
    start = time.monotonic()
    counts, pss, seen = Counter(), Counter(), set()
    by_desktop = defaultdict(Counter)
    unreadable = gone = 0
    for folder, _, names in os.walk(group):
        if "cgroup.procs" not in names:
            continue
        try:
            members = (Path(folder) / "cgroup.procs").read_text().split()
        except FileNotFoundError:
            continue
        desk = re.search(r"/(?:agent-desktop@([0-9a-f]+)\.service|t3os-space-(\d+)\.slice)(?:/|$)", folder)
        for pid in members:
            if pid in seen:
                continue
            try:
                root = Path("/proc", pid)
                if (root / "cgroup").read_text().strip() != "0::" + folder.removeprefix("/sys/fs/cgroup"):
                    gone += 1
                    continue
                label = role(root)
                fields = (root / "smaps_rollup").read_text().splitlines()
                kib = next(int(s.split()[1]) for s in fields if s.startswith("Pss:"))
            except (FileNotFoundError, ProcessLookupError, StopIteration):
                gone += 1
                continue
            except PermissionError:
                unreadable += 1
                continue
            seen.add(pid)
            counts[label] += 1
            pss[label] += kib
            if desk:
                by_desktop[desk[1] or desk[2]][label] += 1
    return dict(pss_kib=dict(pss), counts=dict(counts), desks=dict(by_desktop),
                unreadable=unreadable, gone=gone, sample_ms=round(1000 * (time.monotonic() - start), 3))


def main(arm, seed, program="run"):
    if program not in ("run", "live"):
        raise ValueError("Unknown replay")
    assert os.getuid() == 0 and arm in ("t3", "own", "opt", "box", "rc3") and seed.isdecimal()
    account = pwd.getpwnam("lab" + arm)
    uid, home = account.pw_uid, account.pw_dir
    assert uid >= 1000 and home == "/home/lab" + arm
    runtime = f"/run/user/{uid}"
    group = Path(f"/sys/fs/cgroup/user.slice/user-{uid}.slice")
    address = Path(f"/run/paired-{uid}.sock")
    env = dict(HOME=home, USER=account.pw_name, LOGNAME=account.pw_name, LANG="C.UTF-8",
               PATH=home + "/.local/bin:/usr/local/bin:/usr/bin:/bin", XDG_RUNTIME_DIR=runtime,
               DBUS_SESSION_BUS_ADDRESS=f"unix:path={runtime}/bus")
    os.umask(0o077)
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(str(address))
        try:
            os.chown(address, uid, account.pw_gid)
            server.listen(2)
            server.settimeout(.3)
            command = ["/usr/bin/systemd-run", "--user", "--quiet", "--scope", "--",
                       "/usr/bin/python3", "-Bu", home + f"/lab/{program}.py", arm, seed]
            with subprocess.Popen(command, cwd=home, env=env, user=uid,
                                  group=account.pw_gid, extra_groups=[]) as runner:
                while runner.poll() is None:
                    try:
                        client, _ = server.accept()
                    except TimeoutError:
                        continue
                    with client:
                        if struct.unpack("3i", client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1] != uid:
                            continue
                        client.settimeout(3)
                        try:
                            client.sendall(json.dumps(snapshot(group)).encode())
                        except (BrokenPipeError, TimeoutError):
                            pass
                return runner.returncode
        finally:
            address.unlink()


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
