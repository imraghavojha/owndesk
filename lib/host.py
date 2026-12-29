"""Shared, bounded, read-only probes for the installer and operating commands."""
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import stat
import subprocess
import time
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path("/run/user") / str(os.getuid())
DEFAULT_PREFIX = Path.home() / ".local/lib/owndesk"
TIMER = "agent-desktop-reaper.timer"
UNITS = (TIMER, "agent-desktop-reaper.service", "agent-desktop@.service", "agent-desktops.slice")
CLIENTS = ("codex", "claude", "opencode")


class Result(NamedTuple):
    code: int
    out: str = ""
    err: str = ""


def run(argv, *, timeout=4, env=None, limit=512 * 1024):
    """No inherited stdin or pager. Bound both pipes, including orphaned writers."""
    env = dict(os.environ if env is None else env, LC_ALL="C.UTF-8", SYSTEMD_COLORS="0",
               SYSTEMD_PAGER="cat", GIT_OPTIONAL_LOCKS="0", PYTHONDONTWRITEBYTECODE="1")
    for key in ("BASH_ENV", "ENV"):
        env.pop(key, None)
    end = time.monotonic() + timeout
    try:
        child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, start_new_session=True, env=env)
    except OSError:
        return Result(127)
    with child, selectors.DefaultSelector() as poll:
        out, err = bytearray(), bytearray()
        poll.register(child.stdout, selectors.EVENT_READ, out)
        poll.register(child.stderr, selectors.EVENT_READ, err)
        try:
            while poll.get_map():
                events = poll.select(max(0, end - time.monotonic()))
                if not events or time.monotonic() >= end:
                    return Result(124)
                for key, _ in events:
                    block = os.read(key.fd, 65536)
                    if not block:
                        poll.unregister(key.fileobj)
                    else:
                        if len(out) + len(err) + len(block) > limit:
                            return Result(125)
                        key.data.extend(block)
            code = child.wait(timeout=max(0, end - time.monotonic()))
            return Result(code, out.decode(errors="replace").strip(), err.decode(errors="replace").strip())
        except subprocess.TimeoutExpired:
            return Result(124)
        finally:
            if child.returncode is None:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass


def manager_env(runtime=RUNTIME):
    return dict(os.environ, XDG_RUNTIME_DIR=str(runtime), DBUS_SESSION_BUS_ADDRESS=f"unix:path={runtime}/bus")


def manager_runtime(runtime):
    try:
        info = runtime.lstat()
        bus = (runtime / "bus").lstat()
        return (stat.S_ISDIR(info.st_mode) and not info.st_mode & 0o077 and
                stat.S_ISSOCK(bus.st_mode) and info.st_uid == bus.st_uid == os.getuid())
    except OSError:
        return False


def ctl(*args, runtime=RUNTIME, timeout=4):
    return run(["systemctl", "--user", *args], env=manager_env(runtime), timeout=timeout)


def config_home():
    default = Path.home() / ".config"
    configured = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    if "AGENT_DESKTOP_TOKEN" in os.environ or not configured.is_absolute():
        return default
    # An SSH login can inherit an unrelated or inaccessible XDG directory.
    # Prefer the managed home links if this login has no unit of its own.
    unit = Path("systemd/user/agent-desktop@.service")
    if configured != default and (default / unit).is_symlink() and not os.path.lexists(configured / unit):
        return default
    return configured


def probe_env(key):
    # No client configuration, forwarded agents, tokens or private display values.
    return dict(HOME=str(Path.home()), PATH="/usr/bin:/bin", LANG="C.UTF-8",
                XDG_CONFIG_HOME=str(config_home()), XDG_RUNTIME_DIR=str(RUNTIME),
                DBUS_SESSION_BUS_ADDRESS=f"unix:path={RUNTIME}/bus", AGENT_DESKTOP_ID=key, T3CODE_THREAD_ID=key)


def capacity():
    # The allocator remains the authority, including override precedence and fallback.
    result = run(["bash", "--noprofile", "--norc", "-c", 'source "$1"; desktop_cap',
                  "capacity", ROOT / "lib/common.sh"])
    if not result.code and re.fullmatch("[1-8]", result.out):
        return int(result.out), not result.err
    return None, False


def space(path):
    """Space available to this uid. f_files == 0 means no inode limit is reported."""
    try:
        while not path.exists() and path != path.parent:
            if path.is_symlink():
                return None
            path = path.parent
        info = os.statvfs(path)
        if not path.is_dir() or not os.access(path, os.W_OK | os.X_OK) or info.f_flag & os.ST_RDONLY:
            return None
        return {"free_mib": max(0, info.f_bavail * info.f_frsize // 2**20),
                "free_inodes": max(0, info.f_favail) if info.f_files else None}
    except OSError:
        return None


def disk_status(info, build=False):
    if info is None:
        return "fail"
    mib, files = info["free_mib"], info["free_inodes"]
    if mib < (1024 if build else 128) or (files is not None and files < (8000 if build else 128)):
        return "fail"
    if mib < 512 or (files is not None and files < 512):
        return "warn"
    return "ok"


class Report:
    """Only static diagnostics or values generated from fixed allowlists belong here."""
    def __init__(self, name):
        self.name = name
        self.checks = []

    def add(self, key, status, fix, detail=""):
        row = {"id": key, "status": status}
        if status != "ok":
            row["fix"] = fix
        if detail:
            row["detail"] = detail
        self.checks.append(row)

    def check(self, key, passed, fix, *, optional=False, detail=""):
        self.add(key, "ok" if passed else ("warn" if optional else "fail"), fix, detail)

    @property
    def failed(self):
        return any(item["status"] == "fail" for item in self.checks)

    def emit(self, as_json=False, redacted=False):
        checks = self.checks
        if redacted:
            checks = [{k: v for k, v in row.items() if k != "detail"} for row in checks]
        if as_json or redacted:
            print(json.dumps({"schema": 1, "command": self.name, "ok": not self.failed,
                              "redacted": redacted, "checks": checks}, sort_keys=True))
        else:
            for row in checks:
                print(" ".join(str(row[k]) for k in ("status", "id", "detail", "fix") if k in row))
        return int(self.failed)


def programs(report, name, commands, optional=False):
    missing = [word for word in commands.split() if not shutil.which(word)]
    report.check("deps." + name, not missing, "Install missing commands from the host package list.",
                 optional=optional, detail="missing " + " ".join(missing) if missing else "")


def preflight(report, prefix, *, build=False, clients=(), runtime=RUNTIME, link=True):
    report.check("host.user", os.getuid() != 0, "Run as the unprivileged desktop owner.")
    desktop = ("xfce4-session xfwm4 xfce4-panel xfdesktop xfsettingsd"
               if shutil.which("xfce4-session") else "openbox")
    programs(report, "session", "bash flock systemctl systemd-run systemd-notify systemd-socket-activate "
             "dbus-run-session dbus-daemon dbus-update-activation-environment gdbus gsettings dconf gio "
             f"findmnt timeout mcookie xauth Xtigervnc {desktop}")
    programs(report, "input", "wmctrl xdotool xdpyinfo xset xsetroot xprop xwininfo scrot xclip identify")
    programs(report, "record", "ffmpeg ffprobe", optional=True)
    report.check("deps.handoff", shutil.which("websockify") and shutil.which("ss") and
                 Path("/usr/share/novnc/vnc.html").is_file(),
                 "Install websockify, iproute2 and novnc for optional handoff.", optional=True)
    report.check("deps.browser", any(os.access("/usr/bin/" + name, os.X_OK) for name in
                 ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")),
                 "Install Chrome or a supported Chromium build for browser tasks.", optional=True)
    py = run(["/usr/bin/python3", "-IB", "-c", "import dbus, gi; from gi.repository import Gio, GLib"])
    report.check("deps.accessibility", not py.code and Path("/usr/share/dbus-1/services/org.a11y.Bus.service").is_file(),
                 "Install python3-dbus, python3-gi, GLib introspection and at-spi2-core.")
    atomic = run(["/usr/bin/python3", "-IB", "-c", "import ctypes; ctypes.CDLL('libatomic.so.1')"])
    report.check("deps.libatomic", not atomic.code, "Install libatomic1 for the Playwright driver.")
    if build:
        programs(report, "build", "git tar cargo rustc cc strip python3")
        # Loading LLVM from a cold package cache can take longer than a status probe.
        result = run(["rustc", "--version"], timeout=20)
        version = re.search(r"(?m)^rustc (\d+)\.(\d+)", result.out)
        detail = {124: "version query timed out", 127: "compiler missing"}.get(
            result.code, "version unavailable" if not version else "found " + version[0])
        report.check("build.rust", not result.code and version and tuple(map(int, version.groups())) >= (1, 75),
                     "Install Rust 1.75 or newer with Cargo.", detail=detail)
        py = run(["python3", "-IB", "-c", "import sys, tkinter, venv; assert sys.version_info >= (3, 10)"])
        pip = run(["python3", "-B", "-m", "pip", "--disable-pip-version-check", "--help"])
        report.check("build.python", not py.code and not pip.code and "--python" in pip.out,
                     "Install matching Python 3.10+, Tk, venv and pip with --python support.")
    for name in clients:
        report.check("client." + name, bool(shutil.which(name)), "Install the selected client or choose none.")
    try:
        memory = "memory" in Path("/sys/fs/cgroup/cgroup.controllers").read_text().split()
    except OSError:
        memory = False
    report.check("host.cgroup", memory, "Use a systemd host with cgroup v2 and the memory controller.")
    report.check("systemd.runtime", manager_runtime(runtime),
                 "Check the private /run/user/UID directory and user bus. Log in through pam_systemd.")
    manager = ctl("show", "-p", "Version", "--value", runtime=runtime)
    version = re.match(r"\d+", manager.out)
    report.check("systemd.user", not manager.code and version and int(version[0]) >= 254,
                 "Check the systemd user session and user bus. Use systemd 254+ for scope launch.")
    if link:
        linger = run(["loginctl", "show-user", str(os.getuid()), "-p", "Linger", "--value"])
        report.check("systemd.linger", not linger.code and linger.out == "yes",
                     "If work must survive logout, arrange user lingering with the host administrator.", optional=True)
    for key, path in (("release", prefix), ("home", Path.home() / ".local/share/agent-desktop"),
                      ("temp", Path(os.environ.get("TMPDIR", "/tmp")) if build else Path("/tmp")),
                      ("runtime", runtime)):
        info = space(path) if key != "runtime" or runtime.is_dir() else None
        need_build = build and key in ("release", "temp")
        report.add("disk." + key, disk_status(info, need_build),
                   "Check writability, bytes and inodes. Review agent-desktop gc before applying it.",
                   info or "unavailable")
