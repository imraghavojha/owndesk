"""Independent observations of the selected release and its systemd user services."""
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess

HOME = Path.home()
STATE = HOME / ".local/state/agent-desktop"
DATA = HOME / ".local/share/agent-desktop"
RUN = Path(f"/run/user/{os.getuid()}")


def token(thread):
    return sha256(thread.encode()).hexdigest()[:12]


def unit(thread):
    return f"agent-desktop@{token(thread)}.service"


def runtime(thread):
    return RUN / f"agent-desktop-{token(thread)}"


def downloads(release, thread):
    # Releases before the separate folders saved every download in one place.
    separate = "OWNDESK_DOWNLOADS" in (release / "lib/common.sh").read_text()
    return HOME / "Downloads/owndesk" / token(thread) if separate else HOME / "Downloads"


def is_active(thread):
    return properties(unit(thread), "ActiveState")["ActiveState"] == "active"


def thread_env(thread, *, t3=False, **extra):
    env = dict(os.environ, **extra)
    env.pop("T3CODE_THREAD_ID", None)
    env.pop("AGENT_DESKTOP_ID", None)
    env["T3CODE_THREAD_ID" if t3 else "AGENT_DESKTOP_ID"] = thread
    return env


def run_cli(cli, thread, *args, timeout, **options):
    return subprocess.run([cli, *args], env=thread_env(thread, **options),
                          capture_output=True, text=True, timeout=timeout)


def ctl(*args):
    return subprocess.check_output(["systemctl", "--user", *args], text=True, timeout=10).strip()


def properties(name, *keys):
    out = ctl("show", "--property=" + ",".join(keys), name)
    return dict(line.split("=", 1) for line in out.splitlines())


def cgroup(path):
    assert path.startswith("/user.slice/") and ".." not in path
    return Path("/sys/fs/cgroup" + path)


def pids(group):
    result = set()
    for listing in group.rglob("cgroup.procs"):
        try:
            result.update(map(int, listing.read_text().split()))
        except FileNotFoundError:
            continue
    return result


def argv(pid):
    return [os.fsdecode(a) for a in Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0") if a]


def matches(command, path):
    return any(a.startswith("/") and Path(a).exists() and Path(a).samefile(path) for a in command[:4])


def is_worker(args, release):
    # Forked workers retain the factory command line inside the desktop unit.
    factory = release / "mcp/preload.py"
    return matches(args, release / "mcp/worker.py") or (factory.is_file() and matches(args, factory))


def worker_pid(group, release):
    targets = []
    for pid in pids(group):
        try:
            if is_worker(argv(pid), release):
                targets.append(pid)
        except (FileNotFoundError, ProcessLookupError):
            continue
    pid, = targets
    return pid


def verify_desktop(release, thread, *, chrome=False, worker=True):
    """Require the real selected unit, binaries and paths. Return the display and bus identities."""
    name = unit(thread)
    fields = properties(name, "ActiveState", "MainPID", "ControlGroup", "FragmentPath", "ExecStart",
                        "MemoryMax", "MemoryHigh", "Slice", "KillMode")
    assert fields["ActiveState"] == "active" and fields["KillMode"] == "control-group"
    assert fields["Slice"] == "agent-desktops.slice"
    assert Path(fields["FragmentPath"]).samefile(release / "systemd/agent-desktop@.service")
    executable = re.search(r"path=(.*?) ;", fields["ExecStart"])
    assert executable and Path(executable[1]).samefile(release / "bin/agent-desktop")
    group = cgroup(fields["ControlGroup"])
    assert group.name == name and group.parent.name == "agent-desktops.slice"
    assert int((group / "memory.high").read_text()) == int(fields["MemoryHigh"]) == 2048 << 20
    assert int((group / "memory.max").read_text()) == int(fields["MemoryMax"]) == 2816 << 20
    assert int((group.parent / "memory.max").read_text()) == 5 << 30
    members = pids(group)
    assert int(fields["MainPID"]) in members
    commands = {}
    for pid in members:
        try:
            commands[pid] = argv(pid)
        except (FileNotFoundError, ProcessLookupError):
            continue
    root = runtime(thread)
    openbox = (root / "openbox").exists()
    session = ("openbox",) if openbox else (
        "xfce4-session", "xfwm4", "xfsettingsd", "xfce4-panel", "xfdesktop")
    for app in ("Xtigervnc", *session, "dbus-daemon"):
        assert any(a and Path(a[0]).name == app and Path(f"/proc/{pid}/exe").samefile(f"/usr/bin/{app}")
                   for pid, a in commands.items()), f"wrong or missing {app} in service"
    # Before first use the systemd listener must be waiting for this release's
    # launcher. Once activated, verify the actual interpreter and program.
    launchers = []
    manager = int((root / "manager").read_text()) if (root / "manager").is_file() else None
    for pid, args in commands.items():
        if not args:
            continue
        if pid == manager:
            assert openbox and matches(args, release / "lib/pool.py")
            assert Path(f"/proc/{pid}/exe").samefile("/usr/bin/python3")
            launchers.append(pid)
        elif Path(args[0]).name == "systemd-socket-activate":
            assert Path(f"/proc/{pid}/exe").samefile("/usr/bin/systemd-socket-activate")
            assert f"--listen={root}/apps.sock" in args and not (root / "apps.ready").exists()
            assert not chrome and matches(args[args.index("--")+1:], release / "lib/apps.py")
            launchers.append(pid)
        elif matches(args, release / "lib/apps.py") and "serve" in args:
            assert Path(f"/proc/{pid}/exe").samefile("/usr/bin/python3")
            launchers.append(pid)
    assert len(launchers) == 1 and (root / "apps.sock").is_socket()
    if openbox:
        leader = commands[int(fields["MainPID"])]
        assert "_service-start" in leader and (matches(leader, release / "bin/agent-desktop")
                                               or matches(leader, release / "lib/session"))
    else:
        assert any(matches(a, release / "lib/session") for a in commands.values())
    if worker:
        assert any(is_worker(a, release) for a in commands.values()), "missing worker"
        for pid, args in commands.items():
            if is_worker(args, release):
                parent = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
                binary = release / "mcp/owndesk-mcp"
                factory = release / "mcp/preload.py"
                if factory.is_file() and matches(args, factory):
                    assert openbox and matches(argv(parent), factory)
                    assert Path(f"/proc/{parent}/cgroup").read_text().strip().endswith(
                        f"/owndesk-workers-{release.name}.service")
                elif binary.is_file():
                    assert Path(f"/proc/{parent}/exe").samefile(binary) and matches(argv(parent), binary)
                    assert Path(argv(parent)[1]).parent.samefile(release / "mcp/.venv/bin")
                else:
                    assert matches(argv(parent), release / "mcp/server.py")
                    assert Path(argv(parent)[0]).parent.samefile(release / "mcp/.venv/bin")
                assert Path(args[0]).parent.samefile(release / "mcp/.venv/bin")
    display, bus = (root / "display").read_text().splitlines()
    assert re.fullmatch(":[2-9][0-9]", display) and bus.startswith("unix:") and str(RUN / "bus") not in bus
    assert (root / "vnc.sock").is_socket() and (root / "vnc.sock").stat().st_mode & 0o777 == 0o600
    assert (STATE / token(thread) / "thread-id").read_text().strip() == thread
    vnc, = (a for a in commands.values() if a and Path(a[0]).name == "Xtigervnc")
    assert display in vnc and str(root / "Xauthority") in vnc and str(root / "vnc.sock") in vnc
    if chrome:
        profile = DATA / token(thread) / "chrome"
        browser = int((profile / "SingletonLock").readlink().name.rsplit("-", 1)[1])
        assert browser in members
        # Chrome rewrites argv into a space-delimited process title on Linux.
        command = " " + " ".join(commands[browser]) + " "
        assert f" --user-data-dir={profile} " in command and " --remote-debugging-port=0 " in command
        assert Path(f"/proc/{browser}/exe").samefile("/opt/google/chrome/chrome")
    return display, bus
