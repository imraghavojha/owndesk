"""Launch desktop apps inside the systemd service, with its display and memory limit."""

from contextlib import suppress
import json
import os
from pathlib import Path
import signal
import socket
import socketserver
import subprocess
import sys
import time


def private_bus(runtime):
    """Bring up the same filtered activation directory while X initializes."""
    import runpy
    lib = Path(__file__).resolve().parent
    runpy.run_path(str(lib / "session-bus.py"))["prepare"](runtime / "dbus-services")
    config = runtime / "session-bus.conf"
    config.write_bytes((lib.parent / "config/session-bus.conf").read_bytes())
    daemon = subprocess.Popen(["dbus-daemon", "--nofork", "--print-address=1", "--config-file=" + str(config)],
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
    with daemon.stdout as out:
        address = out.readline(256).decode("ascii").strip()
    if not address.startswith("unix:") or daemon.poll() is not None:
        raise RuntimeError("Private D-Bus startup failed.")
    os.environ["DBUS_SESSION_BUS_ADDRESS"] = address
    print(address, flush=True)
    return daemon


def office_defaults(config):
    # Assemble the whole default tree beside the destination, as in the
    # XFCE path. Never replace a user's existing preference directory.
    import tempfile
    profile = config / "libreoffice"
    if profile.exists() or profile.is_symlink():
        return
    config.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).resolve().parents[1] / "config/libreoffice-preferences.xcu"
    with tempfile.TemporaryDirectory(dir=config, prefix=".libreoffice.") as temporary:
        staging = Path(temporary) / "profile"
        user = staging / "4/user"
        user.mkdir(parents=True)
        (user / "registrymodifications.xcu").write_bytes(source.read_bytes())
        if not profile.exists() and not profile.is_symlink():
            staging.rename(profile)


class DesktopApps(socketserver.UnixStreamServer):
    def __init__(self, runtime, state, size, *, bind=False):
        self.state = state
        self.size = size
        self.recording = None
        self.apps = []
        self.log = (runtime / "apps.log").open("ab", buffering=0)
        self.runtime = runtime
        self.bus = private_bus(runtime) if bind else None
        if bind:
            # Reuse the listener interpreter for profile setup. Publish
            # readiness only after the atomic preferences update completes.
            import runpy
            prefs = runpy.run_path(str(Path(__file__).with_name("chrome-preferences.py")))
            profile = Path(os.environ["XDG_CONFIG_HOME"]).parent / "chrome"
            try:
                prefs["seed_preferences"](profile / "Default/Preferences", Path(os.environ["OWNDESK_DOWNLOADS"]))
            except (OSError, ValueError, TypeError, AttributeError):
                print("Could not seed Chrome preferences.", file=sys.stderr)
            try:
                office_defaults(Path(os.environ["XDG_CONFIG_HOME"]))
            except OSError:
                print("Could not seed LibreOffice preferences.", file=sys.stderr)
            super().__init__(str(runtime / "apps.sock"), AppRequest)
            (runtime / "apps.ready").touch()
            return
        # One pre-bound Unix listener passed by systemd-socket-activate.
        if os.environ.pop("LISTEN_PID", "") != str(os.getpid()) or os.environ.pop("LISTEN_FDS", "") != "1":
            raise ValueError("Expected one application socket.")
        os.environ.pop("LISTEN_FDNAMES", None)
        address = str(runtime / "apps.sock")
        socketserver.BaseServer.__init__(self, address, AppRequest)
        self.socket = socket.socket(fileno=3)
        self.socket.set_inheritable(False)
        if self.socket.getsockname() != address:
            raise ValueError("Application socket does not belong to this desktop.")
        (runtime / "apps.ready").touch()

    def run_app(self, command, cwd=None, *, stdout=None):
        # No inherited stdio or shell. Children stay in the service's cgroup.
        return subprocess.Popen(
            command, cwd=cwd, stdin=subprocess.DEVNULL,
            stdout=self.log if stdout is None else stdout,
            stderr=self.log, start_new_session=True,
        )

    def dispatch(self, action, *args):
        if action == "open-with-pid":
            cwd, command, *arguments = args
            app = self.run_app([command, *arguments], cwd)
            self.apps.append(app)
            return app.pid
        if action == "record-start":
            # Sticky until the unit stops. Even a partially started recording
            # gets the shutdown handshake before the cgroup is signalled.
            (self.runtime / "record-requested").touch()
            return self.start_recording()
        if action in ("record-stop", "shutdown"):
            if action == "shutdown" and self.recording is None:
                return ""
            return self.stop_recording()
        raise ValueError(f"Unknown application request {action}")

    def service_actions(self, *_signal):
        if self.bus is not None and self.bus.poll() is not None:
            raise SystemExit("Private D-Bus exited.")
        self.apps = [app for app in self.apps if app.poll() is None]
        # Keep its exit status for stop_recording to validate the file later.
        if self.recording:
            self.recording[0].poll()

    def start_recording(self):
        import tempfile
        if self.recording:
            if self.recording[0].poll() is None:
                return str(self.recording[1])
            # Validate a previous early exit before replacing the last reference to its file.
            try:
                self.stop_recording()
            except ValueError as exc:
                print(exc, file=sys.stderr)
        directory = self.state / "recordings"
        directory.mkdir(exist_ok=True)
        fd, name = tempfile.mkstemp(
            dir=directory, prefix=time.strftime("%Y%m%d-%H%M%S-"), suffix=".mp4",
        )
        os.close(fd)
        path = Path(name)
        process = None
        try:
            # A file keeps progress writes from blocking after startup.
            with tempfile.TemporaryFile(dir=directory) as progress:
                process = self.run_app([
                    "ffmpeg", "-nostdin", "-y", "-loglevel", "warning",
                    "-progress", "pipe:1", "-stats_period", "0.25",
                    "-f", "x11grab", "-framerate", "15", "-video_size", self.size,
                    "-i", os.environ["DISPLAY"], "-c:v", "libx264", "-preset", "ultrafast",
                    "-threads", "1", "-pix_fmt", "yuv420p", name,
                ], stdout=progress)
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline and process.poll() is None:
                    report = os.pread(progress.fileno(), 65536, 0)
                    for line in report.split(b"\n")[:-1]:
                        if line.startswith(b"frame=") and int(line[6:]) > 0:
                            self.recording = process, path
                            return name
                    time.sleep(0.05)
                raise ValueError(f"ffmpeg did not encode a frame within 5 seconds. See {self.log.name}.")
        except (OSError, ValueError):
            if process is not None:
                process.kill()
                process.wait()
            path.unlink(missing_ok=True)
            raise

    def stop_recording(self):
        if self.recording is None:
            raise ValueError("No screen recording is active.")
        process, path = self.recording
        if process.poll() is None:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        self.recording = None
        if process.returncode in (0, 255):
            try:
                frames = subprocess.check_output([
                    "ffprobe", "-v", "error", "-select_streams", "v:0",
                    "-show_entries", "stream=nb_frames", "-of", "csv=p=0", str(path),
                ], stderr=self.log, timeout=2).strip()
                if frames.isdigit() and int(frames) > 0:
                    return str(path)
            except (OSError, subprocess.SubprocessError):
                pass
        path.unlink(missing_ok=True)
        raise ValueError(f"ffmpeg did not finish a valid recording. See {self.log.name}.")


class AppRequest(socketserver.StreamRequestHandler):
    timeout = 8

    def handle(self):
        try:
            message = self.rfile.readline(1024 * 1024)
            action, *args = json.loads(message)
            response = {"output": self.server.dispatch(action, *args)}
        except (OSError, TypeError, ValueError) as exc:
            response = {"error": str(exc)}
        self.wfile.write(json.dumps(response).encode() + b"\n")


def request(runtime, args):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(10)
        client.connect(str(runtime / "apps.sock"))
        client.sendall(json.dumps(args).encode() + b"\n")
        with client.makefile("rb") as stream:
            result = json.loads(stream.readline())
    if "error" in result:
        raise ValueError(result["error"])
    return result["output"]


def launch_command(app, arguments):
    if app == "chrome":
        return ["google-chrome", *arguments]
    if app == "obsidian":
        return [app, "--ozone-platform=x11", "--force-renderer-accessibility", *arguments]
    if app.endswith(".desktop"):
        from gi.repository import Gio
        try:
            entry = (Gio.DesktopAppInfo.new_from_filename(os.path.abspath(app)) if "/" in app
                     else Gio.DesktopAppInfo.new(app))
        except TypeError:
            raise ValueError(f"Desktop entry {app!r} is unavailable.") from None
        if entry is None or entry.get_is_hidden():
            raise ValueError(f"Desktop entry {app!r} is unavailable.")
        return ["gio", "launch", "--", entry.get_filename(), *arguments]
    return [app, *arguments]


def x_client_pid(xid):
    """Resolve PID-less windows (including Tk) through local X-Resource 1.2."""
    import ctypes as c

    class Spec(c.Structure):
        _fields_ = [("client", c.c_ulong), ("mask", c.c_uint)]

    class Value(c.Structure):
        _fields_ = [("spec", Spec), ("length", c.c_long), ("data", c.c_void_p)]

    def bind(fn, result, *args):
        fn.argtypes, fn.restype = args, result
        return fn

    try:
        x = c.CDLL("libX11.so.6")
        res = c.CDLL("libXRes.so.1")
        version = bind(res.XResQueryVersion, c.c_int, c.c_void_p, c.POINTER(c.c_int), c.POINTER(c.c_int))
        query = bind(res.XResQueryClientIds, c.c_int, c.c_void_p, c.c_long, c.POINTER(Spec),
                     c.POINTER(c.c_long), c.POINTER(c.POINTER(Value)))
        get_pid = bind(res.XResGetClientPid, c.c_int, c.POINTER(Value))
        destroy = bind(res.XResClientIdsDestroy, None, c.c_long, c.POINTER(Value))
    except (OSError, AttributeError):
        return 0
    connection = bind(x.XOpenDisplay, c.c_void_p, c.c_char_p)(None)
    if not connection:
        return 0
    try:
        major, minor = c.c_int(), c.c_int()
        if not version(connection, c.byref(major), c.byref(minor)) or (major.value, minor.value) < (1, 2):
            return 0
        count, results = c.c_long(), c.POINTER(Value)()
        spec = Spec(int(xid, 16), 2)  # XRES_CLIENT_ID_PID_MASK
        query(connection, 1, c.byref(spec), c.byref(count), c.byref(results))
        if results:
            try:
                if count.value == 1:
                    return max(0, get_pid(results))
            finally:
                destroy(count, results)
        return 0
    finally:
        bind(x.XCloseDisplay, c.c_int, c.c_void_p)(connection)


def app_windows():
    try:
        rows = subprocess.check_output(["wmctrl", "-lp", "-x"], text=True, errors="replace", timeout=2)
    except subprocess.CalledProcessError:
        return []  # A window vanished while it was being listed. The caller looks again.
    return [row.split(maxsplit=5) for row in rows.splitlines() if len(row.split()) >= 5]


def launched_process(owner, pid):
    if not owner:
        return False
    with suppress(ProcessLookupError, PermissionError, FileNotFoundError):
        if os.getsid(owner) == pid:
            return True
        # A descendant can start a new session before mapping its window.
        while owner > 1:
            if owner == pid:
                return True
            stat = Path(f"/proc/{owner}/stat").read_bytes().rsplit(b")", 1)[1].split()
            owner = int(stat[1])
    return False


def launcher_exited(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_bytes().rsplit(b")", 1)[1].split()[0] == b"Z"
    except FileNotFoundError:
        return True


def app_classes(app):
    from gi.repository import Gio
    name = Path(app).name.removesuffix(".desktop")
    classes = {name.casefold()}
    # PyGObject reports a missing desktop entry as a constructor error.
    with suppress(TypeError):
        entry = Gio.DesktopAppInfo.new(name + ".desktop")
        if entry.get_startup_wm_class():
            classes.add(entry.get_startup_wm_class().casefold())
    if app == "chrome":
        classes.update(("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"))
    return classes


def wait_window(app, pid, before, timeout, *, new_only=False):
    classes = None
    start = time.monotonic()
    deadline = start + timeout
    previous = None
    while time.monotonic() < deadline:
        rows = [row for row in app_windows() if not new_only or row[0] not in before]
        candidates = [row for row in rows if row[2].isdigit() and
                      launched_process(int(row[2]) or x_client_pid(row[0]), pid)]
        if not candidates and launcher_exited(pid):
            # Look up desktop metadata only for the class fallback. A live
            # launcher cannot claim an unrelated window of the same class.
            if classes is None:
                classes = app_classes(app)
            candidates = [row for row in rows if classes.intersection(row[3].casefold().split("."))]
        new = [row for row in candidates if row[0] not in before]
        targets = new or candidates
        if len(targets) == 1:
            row = targets[0]
            xid = row[0]
            if xid == previous:
                info = subprocess.run(["xwininfo", "-id", xid, "-stats"], capture_output=True, timeout=2)
                if b"Map State: IsViewable" in info.stdout:
                    kind = subprocess.run(["xprop", "-id", xid, "_NET_WM_WINDOW_TYPE"], capture_output=True, timeout=2)
                    if kind.returncode == 0 and b"_NET_WM_WINDOW_TYPE_SPLASH" not in kind.stdout:
                        return row
            previous = xid
        else:
            previous = None
        # Recheck quickly at launch and once one window appears. Keep
        # the lower polling rate for applications with longer load times.
        time.sleep(.02 if previous is not None or time.monotonic() < start + .15 else .1)
    print(f"Launch accepted. Timed out waiting for one mapped {app} window.", file=sys.stderr)
    return None


def main():
    operation, *args = sys.argv[1:]
    try:
        if operation == "serve":
            bind = args[:1] == ["--bind"]
            runtime, state, size = args[int(bind):]
            with DesktopApps(Path(runtime), Path(state), size, bind=bind) as server:
                # Reap apps on exit. The normal post-request pass also covers
                # a child that exits before dispatch has appended its Popen.
                signal.signal(signal.SIGCHLD, server.service_actions)
                server.service_actions()
                server.serve_forever(poll_interval=None)
        elif operation == "wait":
            pid, seconds, known, app = args
            row = wait_window(app, int(pid), set(known.split()), float(seconds), new_only=True)
            if row is None:
                sys.exit(124)
            print(row[0])
        elif operation in {"open", "launch"}:
            worker = operation == "launch"
            if worker:
                runtime, lock, seconds, known, app, *arguments = args
                before, timeout = set(known.split()), float(seconds)
            else:
                runtime, wait, app, *arguments = args
                timeout = {"accept": 0, "strict": 15, "observe": 3}[wait]
                before = {row[0] for row in app_windows()} if timeout else set()
            command = launch_command(app, arguments)
            pid = request(Path(runtime), ["open-with-pid", os.getcwd(), *command])
            if worker:
                # Release input at acceptance, as before. An application can
                # wait for a window longer than a human wants to wait for input.
                os.close(int(lock))
            if timeout:
                row = wait_window(app, pid, before, timeout, new_only=worker)
                if row is None:
                    sys.exit(124)
                print(row[0] if worker else " ".join(row))
            else:
                print(pid)
        elif operation == "request":
            output = request(Path(args[0]), args[1:])
            if output:
                print(output)
        else:
            raise ValueError(f"Unknown launcher operation {operation}")
    except (OSError, ValueError) as exc:
        sys.exit(f"ERROR {exc}")


if __name__ == "__main__":
    main()
