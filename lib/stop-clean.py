"""Find and terminate processes left behind by one private desktop."""

import argparse
from contextlib import suppress
import errno
import fcntl
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import sys
import time


DESKTOP_UNIT = re.compile(rb"(?m)^(0::/[^\n]*?/agent-desktop@([0-9a-f]{12})\.service)(?:/|$)")
DISPLAY = re.compile(rb":[2-9][0-9]")


def display_pattern(runtime):
    for name in ("display-reservation", "display"):
        try:
            display = (runtime / name).read_bytes().partition(b"\n")[0]
        except FileNotFoundError:
            continue
        if DISPLAY.fullmatch(display):
            return display
    return b""


def desktop_membership(process, token, cgroup, runtime, display):
    """Return True for owned processes, False for ambiguous matches, None otherwise."""
    group = DESKTOP_UNIT.search((process / "cgroup").read_bytes())
    if group:
        owned = group[1] == cgroup if cgroup is not None else group[2] == token
        return True if owned else None
    if process.stat().st_uid != os.getuid():
        return None
    raw = (process / "environ").read_bytes()
    # Both the desktop marker and every private runtime path contain the
    # token. Most processes have neither it nor an X11 display.
    if token not in raw and b"DISPLAY=" not in raw:
        return None
    env = dict(entry.split(b"=", 1) for entry in raw.split(b"\0") if b"=" in entry)
    marked = env.get(b"AGENT_DESKTOP_TOKEN") == token
    same_display = display is not None and display.fullmatch(env.get(b"DISPLAY", b"")) is not None
    if marked and same_display:
        return True
    if marked or same_display or any(value == runtime or value.startswith(runtime + b"/")
                                    for value in env.values()):
        return False
    return None


def scan(token, cgroup, runtime, display, check, signaled, reported, peer=None):
    remaining = []
    for process in Path("/proc").iterdir():
        if not process.name.isdigit() or int(process.name) in (os.getpid(), peer):
            continue
        pid = int(process.name)
        try:
            owned = desktop_membership(process, token, cgroup, runtime, display)
            if owned is None:
                continue
            comm = (process / "comm").read_text(errors="replace").strip()
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        if not owned:
            if pid not in reported:
                print(f"Leaving ambiguous desktop process {pid} ({comm}) running", file=sys.stderr)
                reported.add(pid)
            continue
        remaining.append(f"{pid} ({comm})")
        if check or pid in signaled:
            continue
        # Only open a handle for a process we may signal. Recheck ownership
        # with the PID pinned, in case it was recycled since the first read.
        try:
            pidfd = os.pidfd_open(pid)
        except OSError as error:
            if error.errno in (errno.ESRCH, errno.EINVAL):
                continue  # Invalidated PID. The next sweep must still prove it gone.
            raise
        try:
            if desktop_membership(process, token, cgroup, runtime, display) is True:
                print(f"Killing remaining desktop process {pid} ({comm})", file=sys.stderr)
                signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                signaled.add(pid)
        except (FileNotFoundError, ProcessLookupError):
            pass
        except PermissionError as exc:
            print(exc, file=sys.stderr)
        finally:
            os.close(pidfd)
    return remaining


def reclaim_display(display, expected=None):
    """Under the display allocation lock, remove only a verifiably stale pair."""
    number = display[1:].decode("ascii")
    lock = Path(f"/tmp/.X{number}-lock")
    socket = Path(f"/tmp/.X11-unix/X{number}")
    try:
        info = lock.lstat()
        if info.st_uid != os.getuid() or not stat.S_ISREG(info.st_mode) or info.st_size > 64:
            return
        pid = lock.read_bytes().strip()
        if not re.fullmatch(rb"[1-9][0-9]{0,9}", pid) or (expected is not None and pid != expected):
            return
        if Path(f"/proc/{int(pid)}").exists():
            return
        try:
            info = socket.lstat()
        except FileNotFoundError:
            pass
        else:
            if info.st_uid != os.getuid() or not stat.S_ISSOCK(info.st_mode):
                return
            # A stale lock alone cannot establish that a second server hasn't
            # bound the path. Leave bound endpoints alone, without connecting.
            try:
                suffix = b" " + os.fsencode(socket)
                with Path("/proc/net/unix").open("rb") as sockets:
                    if any(row.rstrip(b"\n").endswith(suffix) for row in sockets):
                        return
            except OSError:
                return
            socket.unlink()
        lock.unlink()
    except FileNotFoundError:
        pass  # The X server finished its own cleanup.


def main(peer=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("token")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--display", type=os.fsencode, help="display to check after its runtime is gone")
    parser.add_argument("--reclaim", type=os.fsencode, help="check a display during allocation")
    args = parser.parse_args()
    if args.reclaim is not None:
        if args.check or args.display or not DISPLAY.fullmatch(args.reclaim):
            parser.error("invalid allocation request")
        return reclaim_display(args.reclaim)
    if not re.fullmatch(r"[0-9a-f]{12}", args.token):
        parser.error("invalid desktop token")
    token = args.token.encode()
    cgroup = None
    if not args.check:
        # ExecStopPost runs inside the unit. Match its full cgroup path before signaling.
        group = DESKTOP_UNIT.search(Path("/proc/self/cgroup").read_bytes())
        if group is None or group[2] != token:
            sys.exit("Desktop cleanup must run inside the desktop cgroup.")
        cgroup = group[1]
    runtime = Path(f"/run/user/{os.getuid()}/agent-desktop-{args.token}")
    if args.display is not None and (not args.check or not DISPLAY.fullmatch(args.display)):
        parser.error("--display requires --check and a desktop display between :20 and :99")
    number = args.display or display_pattern(runtime)
    display = re.compile(rb"(?:unix)?" + number + rb"(?:\.\d+)?") if number else None
    signaled = set()
    reported = set()
    deadline = time.monotonic() + 2
    while remaining := scan(token, cgroup, os.fsencode(runtime), display, args.check, signaled, reported, peer):
        if args.check or time.monotonic() >= deadline:
            sys.exit("Remaining desktop processes: " + ", ".join(remaining))
        time.sleep(0.05)

    if not args.check:
        # The names match lib/common.sh. Keep downloads unless there are none.
        scratch = Path(f"/tmp/owndesk-{args.token}")
        if scratch.is_dir() and not scratch.is_symlink() and scratch.stat().st_uid == os.getuid():
            shutil.rmtree(scratch, ignore_errors=True)
        with suppress(OSError):
            (Path.home() / "Downloads/owndesk" / args.token).rmdir()

    # The X server can still be running at the start of ExecStopPost. Check
    # after sweeping the cgroup, while this unit still reserves the display.
    if (not args.check and number and (runtime / "xpid").is_file()
            and (runtime / "display-reservation").is_file()):
        with (runtime.parent / "agent-desktop-displays.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if (runtime / "display-reservation").read_bytes() == number + b"\n":
                reclaim_display(number, (runtime / "xpid").read_bytes().strip())


if __name__ == "__main__":
    main()
