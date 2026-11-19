"""Find and terminate processes left behind by one private desktop."""

import argparse
import os
from pathlib import Path
import re
import signal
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
    env = dict(entry.split(b"=", 1) for entry in (process / "environ").read_bytes().split(b"\0")
               if b"=" in entry)
    marked = env.get(b"AGENT_DESKTOP_TOKEN") == token
    same_display = display is not None and display.fullmatch(env.get(b"DISPLAY", b"")) is not None
    if marked and same_display:
        return True
    if marked or same_display or any(value == runtime or value.startswith(runtime + b"/")
                                    for value in env.values()):
        return False
    return None


def scan(token, cgroup, runtime, display, check, signaled, reported):
    remaining = []
    for process in Path("/proc").iterdir():
        if not process.name.isdigit() or int(process.name) == os.getpid():
            continue
        pid = int(process.name)
        try:
            pidfd = os.pidfd_open(pid)
        except ProcessLookupError:
            continue
        try:
            owned = desktop_membership(process, token, cgroup, runtime, display)
            if owned is None:
                continue
            comm = (process / "comm").read_text(errors="replace").strip()
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        else:
            if not owned:
                if pid not in reported:
                    print(f"Leaving ambiguous desktop process {pid} ({comm}) running", file=sys.stderr)
                    reported.add(pid)
                continue
            remaining.append(f"{pid} ({comm})")
            if not check and pid not in signaled:
                print(f"Killing remaining desktop process {pid} ({comm})", file=sys.stderr)
                try:
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                except ProcessLookupError:
                    continue
                except PermissionError as exc:
                    print(exc, file=sys.stderr)
                signaled.add(pid)
        finally:
            os.close(pidfd)
    return remaining


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("token")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--display", type=os.fsencode, help="display to check after its runtime is gone")
    args = parser.parse_args()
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
    while remaining := scan(token, cgroup, os.fsencode(runtime), display, args.check, signaled, reported):
        if args.check or time.monotonic() >= deadline:
            sys.exit("Remaining desktop processes: " + ", ".join(remaining))
        time.sleep(0.05)


if __name__ == "__main__":
    main()
