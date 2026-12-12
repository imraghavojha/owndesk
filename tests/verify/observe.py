"""One CI measurement process outside the measured user slice, only for the duration of verify.service.

Chrome's sandbox can deny the desktop user access to renderer smaps. The observer reads resource
counters only for the disposable user slice. It accepts no paths, PIDs or commands from the client.
"""
from collections import Counter
import json
import os
from pathlib import Path
import pwd
import socket
import subprocess
import sys


def read_process(pid):
    root = Path("/proc") / str(pid)
    stat = (root / "stat").read_bytes().rsplit(b") ", 1)[1].split()
    if stat[0] in (b"Z", b"X"):
        return None
    pss = next(int(line.split()[1]) for line in (root / "smaps_rollup").read_text().splitlines()
               if line.startswith("Pss:"))
    switches = 0
    for task in (root / "task").iterdir():
        try:
            switches += int((task / "schedstat").read_text().split()[2])
        except (FileNotFoundError, ProcessLookupError):
            continue
    # CPU ticks for this process and for children it has waited for.
    return [int(stat[1]), int(stat[19]), pss, int(stat[11]) + int(stat[12]),
            int(stat[13]) + int(stat[14]), switches]


def snapshot(group):
    counts = Counter()
    rows = {}
    for file in group.rglob("cgroup.procs"):
        try:
            members = file.read_text().split()
        except FileNotFoundError:
            continue
        for pid in members:
            try:
                if (row := read_process(pid)) is not None:
                    rows[pid] = row
            except (FileNotFoundError, ProcessLookupError):
                counts["vanished"] += 1
            except (PermissionError, StopIteration):
                counts["unreadable"] += 1
    return {"rows": rows, **counts}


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
    with socket.socket(socket.AF_UNIX) as listener:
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
                        stream.sendall(json.dumps(snapshot(group)).encode())
                return client.returncode
        finally:
            path.unlink()


if __name__ == "__main__":
    sys.exit(main())
