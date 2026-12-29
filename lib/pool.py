"""Per-release desktop manager. Never cache leases, user profiles or unit state."""
import fcntl
import os
from pathlib import Path
import re
import runpy
import signal
import socket
import struct
import sys
import tempfile
import time
import traceback

LIB = Path(__file__).resolve().parent
RELEASE = LIB.parent
RUNTIME = Path("/run/user") / str(os.getuid())
UNIT = re.compile(r"agent-desktop@([0-9a-f]{12})\.service")
LIVE = {"active", "activating", "reloading", "deactivating"}
IDLE = 180


def occupancy(units):
    # Each row includes the current job type, even for a queued start
    # whose unit is still inactive.
    names = {u[0] for u in units if u[3] in LIVE or u[8] == "start"}
    return sorted(match[1] for name in names if (match := UNIT.fullmatch(name)))


def read_units(manager, action, token):
    if action == "occupied":
        units = manager.ListUnitsByPatterns([], ["agent-desktop@*.service"], timeout=2)
        return "\n".join(occupancy(units))
    if action == "guard":
        name = f"agent-desktop@{token}.service"
        viewer = f"agent-desktop-handoff@{token}.service"
        units = manager.ListUnitsByPatterns([], [name, viewer], timeout=2)
        states = {row[0]: (row[3], row[7]) for row in units}
        if (len(states) != len(units) or set(states) - {name, viewer}
                or states.get(name) != ("active", 0)
                or states.get(viewer, ("inactive", 0)) not in (("inactive", 0), ("failed", 0))):
            return None
        return "active"
    if action != "state":
        raise ValueError("Unknown query")
    state = unit_state(manager, token)
    return f"ActiveState={state}\nJob=" if state else None


def unit_state(manager, token):
    name = f"agent-desktop@{token}.service"
    units = manager.ListUnitsByPatterns([], [name], timeout=2)
    if not units:
        return "inactive"
    unit, = units
    if unit[0] != name or unit[7] or unit[3] not in ("active", "inactive", "failed"):
        return None  # Ask the CLI to resolve transitional states.
    return unit[3]


def attach(peer, token):
    # Only a helper of this exact release in the matching service can
    # request a fork. No caller-provided command, PID, cgroup or path.
    proc = Path("/proc") / str(peer)
    if not (proc / "exe").samefile(RELEASE / "mcp/owndesk-mcp"):
        raise ValueError("Unexpected helper")
    raw = (proc / "cgroup").read_text()
    line, = [s for s in raw.splitlines() if s.startswith("0::/")]
    group = Path(line[3:])
    if group.name == ".control":
        unit = group.parent
    else:
        unit = group
    if unit.name != f"agent-desktop@{token}.service" or unit.parent.name != "agent-desktops.slice":
        raise ValueError("Unexpected service")
    env = (proc / "environ").read_bytes()
    (Path("/sys/fs/cgroup") / group.relative_to("/") / "cgroup.procs").write_text("0\n")
    if Path("/proc/self/cgroup").read_text() != raw or (proc / "cgroup").read_text() != raw:
        raise RuntimeError("Private cgroup changed")
    os.environb.clear()
    os.environb.update(dict(item.split(b"=", 1) for item in env.split(b"\0") if item))
    tempfile.tempdir = None


def child(conn, peer, action, token, apps, cleanup):
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)
    attach(peer, token)
    # Acknowledge only after moving. Once accepted the client must never
    # retry. Closing before acceptance leaves the standalone path available.
    conn.sendall(b"+")
    conn.settimeout(None)
    if action == "clean":
        sys.argv = ["stop-clean.py", token]
        cleanup(peer)
        print("Managed desktop cleanup complete", flush=True)
        conn.sendall(b"done\n")
        return
    runtime = RUNTIME / f"agent-desktop-{token}"
    if os.environ["AGENT_DESKTOP_TOKEN"] != token or os.environ["XAUTHORITY"] != str(runtime / "Xauthority"):
        raise RuntimeError("Wrong private environment")
    (runtime / "manager").write_text(str(os.getpid()))
    os.dup2(conn.fileno(), 1, inheritable=False)
    sys.argv = ["apps.py", "serve", "--bind", str(runtime), os.environ["XDG_STATE_HOME"], "1280x800"]
    apps()


def dispatch(conn, manager, apps, cleanup):
    peer, uid, _ = struct.unpack("3i", conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    if uid != os.getuid():
        return
    conn.settimeout(.25)
    with conn.makefile("rb") as stream:
        message = stream.readline(64)
    match = re.fullmatch(rb"(serve|clean|occupied|state|guard) ([0-9a-f]{12})\n", message)
    if not match:
        return
    action, token = [arg.decode() for arg in match.groups()]
    if action in ("occupied", "state", "guard"):
        result = read_units(manager, action, token)
        if result is not None:
            conn.sendall(b"+" + result.encode() + b"\n")
        return
    if os.fork() == 0:
        try:
            # Never pass the manager's listener, D-Bus connection or locks
            # to the desktop. Children use their own service environment.
            for fd in os.listdir("/proc/self/fd"):
                if int(fd) > 2 and int(fd) != conn.fileno():
                    try:
                        os.close(int(fd))
                    except OSError:
                        pass
            child(conn, peer, action, token, apps, cleanup)
        except BaseException:
            traceback.print_exc()
        finally:
            os._exit(0)


def user_manager(runtime):
    import dbus
    bus = dbus.bus.BusConnection(f"unix:path={runtime}/bus")
    return dbus.Interface(bus.get_object("org.freedesktop.systemd1", "/org/freedesktop/systemd1"),
                          "org.freedesktop.systemd1.Manager")


def run():
    import dbus
    os.umask(0o077)
    apps = runpy.run_path(str(LIB / "apps.py"))["main"]
    cleanup = runpy.run_path(str(LIB / "stop-clean.py"))["main"]
    manager = user_manager(RUNTIME)
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)
    path = RUNTIME / f"owndesk-manager-{RELEASE.name}.sock"
    with socket.socket(socket.AF_UNIX) as server:
        # systemd serializes this unit, including recovery after a crash.
        path.unlink(missing_ok=True)
        server.bind(str(path))
        server.listen(32)
        server.settimeout(5)
        last = time.monotonic()
        try:
            while (time.monotonic() - last < IDLE
                   and (RELEASE.parent / "current").resolve() == RELEASE):
                try:
                    conn, _ = server.accept()
                except TimeoutError:
                    continue
                with conn:
                    try:
                        dispatch(conn, manager, apps, cleanup)
                        last = time.monotonic()
                    except (OSError, ValueError, dbus.DBusException) as error:
                        print("Desktop manager request failed:", type(error).__name__, file=sys.stderr)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    with open(RELEASE / ".complete", "rb") as marker:
        pin = os.open(RELEASE, os.O_DIRECTORY | os.O_RDONLY)
        fcntl.flock(pin, fcntl.LOCK_SH | fcntl.LOCK_NB)
        run()
