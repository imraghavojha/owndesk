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
import tempfile
import time


class DesktopApps(socketserver.UnixStreamServer):
    def __init__(self, runtime, state, size):
        self.state = state
        self.size = size
        self.recording = None
        self.apps = []
        self.log = (runtime / "apps.log").open("ab", buffering=0)
        super().__init__(str(runtime / "apps.sock"), AppRequest)

    def run_app(self, command, cwd=None, *, stdout=None):
        # No inherited stdio or shell. Children stay in the service's cgroup.
        return subprocess.Popen(
            command, cwd=cwd, stdin=subprocess.DEVNULL,
            stdout=self.log if stdout is None else stdout,
            stderr=self.log, start_new_session=True,
        )

    def dispatch(self, action, *args):
        if action in ("open", "open-with-pid"):
            cwd, command, *arguments = args
            app = self.run_app([command, *arguments], cwd)
            self.apps.append(app)
            return app.pid if action == "open-with-pid" else ""
        if action == "record-start":
            return self.start_recording()
        if action in ("record-stop", "shutdown"):
            if action == "shutdown" and self.recording is None:
                return ""
            return self.stop_recording()
        raise ValueError(f"Unknown application request {action}")

    def service_actions(self):
        self.apps = [app for app in self.apps if app.poll() is None]

    def start_recording(self):
        if self.recording and self.recording[0].poll() is None:
            return str(self.recording[1])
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


def app_windows():
    rows = subprocess.check_output(["wmctrl", "-lp", "-x"], text=True, errors="replace", timeout=2)
    return [row.split(maxsplit=5) for row in rows.splitlines() if len(row.split()) >= 5]


def wait_window(app, pid, before, timeout):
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
    deadline = time.monotonic() + timeout
    previous = None
    while time.monotonic() < deadline:
        candidates = []
        for row in app_windows():
            xid, _, owner, wm_class = row[:4]
            associated = False
            if owner.isdigit() and int(owner):
                with suppress(ProcessLookupError, PermissionError):
                    associated = os.getsid(int(owner)) == pid
            if associated or classes.intersection(wm_class.casefold().split(".")):
                candidates.append((xid, row))
        new = [candidate for candidate in candidates if candidate[0] not in before]
        targets = new or candidates
        if len(targets) == 1:
            xid, row = targets[0]
            info = subprocess.run(["xwininfo", "-id", xid, "-stats"], capture_output=True, timeout=2)
            if xid == previous and b"Map State: IsViewable" in info.stdout:
                kind = subprocess.run(["xprop", "-id", xid, "_NET_WM_WINDOW_TYPE"], capture_output=True, timeout=2)
                if kind.returncode == 0 and b"_NET_WM_WINDOW_TYPE_SPLASH" not in kind.stdout:
                    print(" ".join(row))
                    return
            previous = xid
        else:
            previous = None
        time.sleep(0.15)
    print(f"Launch accepted. Timed out waiting for one mapped {app} window.", file=sys.stderr)
    sys.exit(124)


def main():
    operation, *args = sys.argv[1:]
    try:
        if operation == "serve":
            runtime, state, size = args
            with DesktopApps(Path(runtime), Path(state), size) as server:
                server.serve_forever()
        elif operation == "open":
            runtime, wait, app, *arguments = args
            before = {row[0] for row in app_windows()} if wait != "accept" else set()
            command = launch_command(app, arguments)
            pid = request(Path(runtime), ["open-with-pid", os.getcwd(), *command])
            if wait != "accept":
                wait_window(app, pid, before, 15 if wait == "strict" else 3)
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
