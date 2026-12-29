"""Run agent code for one MCP front on this thread's private desktop.

The front sends one JSON line per batch on stdin and reads JSON lines on
stdout: {"started": true} once the guard passes, then the result.
"""
import fcntl
import json
import math
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import time
import traceback
from base64 import b64encode
from contextlib import closing, contextmanager, suppress
from functools import cache
from io import BytesIO, TextIOWrapper
from pathlib import Path
from tempfile import TemporaryFile
from types import SimpleNamespace
from weakref import WeakSet

def read_environment(stream):
    def take(size):
        buf = bytearray()
        while len(buf) < size:
            chunk = stream.read(size - len(buf))
            if not chunk:
                raise EOFError("Incomplete environment from the desktop supervisor.")
            buf.extend(chunk)
        return bytes(buf)

    size = int.from_bytes(take(8), "big")
    if not 0 < size <= 8 << 20:
        raise ValueError("Invalid desktop environment size.")
    return dict(entry.split(b"=", 1) for entry in take(size).split(b"\0") if entry)


if __name__ == "__main__" and sys.argv[1:] == ["preload"]:
    # No X connection, user imports or agent code before desktop allocation.
    # -u does not disable buffering for stdin. Use an unbuffered duplicate
    # so the first JSON frame stays on the pipe for main().
    import Xlib.display
    import Xlib.ext.xtest
    import threading
    with os.fdopen(os.dup(0), "rb", buffering=0) as bootstrap:
        environment = read_environment(bootstrap)
    os.environ.clear()
    os.environb.update(environment)
    del environment, sys.argv[1]


namespace = {}
MAX_OUTPUT = 40_000
images = []
initialized = False
SERVER_DIR = Path(__file__).resolve().parent
DESKTOP_CLI = SERVER_DIR.parent / "bin/agent-desktop"
# The front starts each worker with the environment from `agent-desktop _env`.
lease = os.environ.get("AGENT_DESKTOP_LEASE_ID")
bound_display = os.environ.get("DISPLAY")
bound_client = None
first_launch_input = False
bound_authority = os.environ.get("XAUTHORITY")
bound_session_bus = os.environ.get("DBUS_SESSION_BUS_ADDRESS")
lease_path = chrome_profile = None
if "XDG_RUNTIME_DIR" in os.environ:
    lease_path = Path(os.environ["XDG_RUNTIME_DIR"]).parent / "lease"
if "XDG_CONFIG_HOME" in os.environ:
    chrome_profile = Path(os.environ["XDG_CONFIG_HOME"]).parent / "chrome"
downloads = Path(os.environ.get("OWNDESK_DOWNLOADS", Path.home() / "Downloads"))
fast_session = bool(lease and lease_path and (lease_path.parent / "openbox").is_file())
bound_state = Path(os.environ["XDG_STATE_HOME"]) if fast_session else None
batch_thread = None
bound_thread = os.environ.get("T3CODE_THREAD_ID")
bound_token = os.environ.get("AGENT_DESKTOP_TOKEN")
playwright = None
browser_sessions = {}
crashed_pages = WeakSet()
owned = set()


class DesktopChromeError(RuntimeError):
    pass


def png(img):
    buffer = BytesIO()
    img.save(buffer, format="PNG", compress_level=1)
    return buffer.getvalue()


def display(img):
    from PIL import Image
    if isinstance(img, Image.Image):
        img = png(img)
    if not isinstance(img, bytes) or not img.startswith(b"\x89PNG\r\n\x1a\n"):
        raise TypeError("display() expects a PIL image or PNG bytes")
    images.append(img)


@cache
def launcher():
    # Use the same socket protocol and aliases as the CLI. Load by absolute
    # path so a project module named apps cannot shadow the release.
    from importlib.util import module_from_spec, spec_from_file_location
    spec = spec_from_file_location("owndesk_apps", SERVER_DIR.parent / "lib/apps.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def launch_now(argv):
    # The front owns batch.lock until the reply, excluding handoff and
    # eviction. Serialize with explicit stop too. Never retry after send.
    check_display()
    runtime = lease_path.parent
    with (bound_state / "input.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        info = lease_path.stat()
        if f"{info.st_dev}:{info.st_ino}" != lease or not os.path.samestat(info, os.fstat(active_lease().fileno())):
            raise RuntimeError("The private desktop lease changed.")
        if (runtime / "display").read_text().splitlines() != [bound_display, bound_session_bus]:
            raise RuntimeError("The private desktop display changed.")
        apps = launcher()
        command = apps.launch_command(os.fsdecode(argv[0]), [os.fsdecode(arg) for arg in argv[1:]])
        cwd = os.environ.get("OWNDESK_PROJECT_DIR", str(Path.home()))
        return apps.request(runtime, ["open-with-pid", cwd, *command])


def launch(*argv, wait=15):
    global first_launch_input
    if not math.isfinite(wait) or wait < 0:
        raise ValueError("wait must be a finite, nonnegative number of seconds.")
    import threading
    options = ()
    if wait:
        before = " ".join(f"{xid:#010x}" for xid in window_lines())
        options = ("--wait", str(float(wait)), before)
    if (fast_session and argv and batch_thread == threading.get_ident()
            and not os.fsdecode(argv[0]).endswith(".desktop")):
        pid = launch_now(argv)
        first_launch_input = ("browser" if Path(os.fsdecode(argv[0])).name in {
            "chrome", "chrome-temp", "google-chrome", "google-chrome-stable",
            "chromium", "chromium-browser", "firefox"} else "application")
        if not wait:
            return
        # The system interpreter has Gio for startup-class fallback. Wait
        # outside the input lock and never repeat an accepted launch.
        result = subprocess.run(
            ["/usr/bin/python3", "-IB", SERVER_DIR.parent / "lib/apps.py", "wait",
             str(pid), str(float(wait)), before, argv[0]], capture_output=True, timeout=5 + float(wait))
    else:
        result = desktop_command("_launch", *options, *argv,
                                 cwd=os.environ.get("OWNDESK_PROJECT_DIR", Path.home()), timeout=55 + float(wait))
    if result.returncode != 124:
        checked(result)
        if not wait:
            return
        line = window_lines().get(int(result.stdout, 16))
        if line is not None:
            return line
    return f"{windows()}\nNo new app window appeared within {wait:g} seconds."


def chrome_process(profile=None):
    profile = profile or chrome_profile
    lock = profile / "SingletonLock"
    try:
        pid = lock.readlink().name.rsplit("-", 1)[-1]
        started = lock.lstat().st_mtime_ns
        if pid.isascii() and pid.isdecimal():
            proc = Path("/proc") / pid
            # Chrome can rewrite argv into a single, space-delimited title.
            args = b" " + (proc / "cmdline").read_bytes().replace(b"\0", b" ") + b" "
            profile_arg = os.fsencode(f" --user-data-dir={profile} ")
            if (profile_arg in args
                    and (proc / "cgroup").read_bytes() == Path("/proc/self/cgroup").read_bytes()):
                return pid, started, b" --remote-debugging-port=0 " in args
    except FileNotFoundError:
        pass
    return None


def read_chrome_endpoint(started, profile=None):
    profile = profile or chrome_profile
    # Chrome can leave this file behind when it exits. The lock is per launch.
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with suppress(OSError), os.fdopen(os.open(profile / "DevToolsActivePort", flags), "rb") as endpoint:
        info = os.fstat(endpoint.fileno())
        if stat.S_ISREG(info.st_mode) and info.st_mtime_ns >= started:
            match = re.fullmatch(rb"([0-9]{1,5})\n(/devtools/browser/[0-9a-f-]{36})\n?", endpoint.read(128))
            if match and 0 < (port := int(match[1])) <= 65535:
                return f"ws://127.0.0.1:{port}{match[2].decode('ascii')}"
    return None


def chrome_endpoint(launched=False, *, profile=None, app="chrome"):
    deadline = time.monotonic() + 45
    while True:
        process = chrome_process(profile)
        if process:
            _, started, debugging = process
            if not debugging:
                raise DesktopChromeError("Close Chrome and reopen it with launch('chrome') to enable browser().")
            endpoint = read_chrome_endpoint(started, profile)
            if endpoint and chrome_process(profile) == process:
                return endpoint
        elif not launched:
            launch(app, "about:blank", wait=0)
            launched = True
        if time.monotonic() >= deadline:
            raise DesktopChromeError("Chrome did not publish a debug endpoint within 45 s. Retry browser().")
        time.sleep(0.05)


def start_playwright():
    from playwright.sync_api import Page, sync_playwright

    Page.expect_download = expect_download
    # Playwright inherits the worker environment when it spawns its Node driver.
    # Limit the driver's young generation and glibc arenas just for that spawn.
    defaults = {
        "NODE_OPTIONS": "--max-semi-space-size=2",
        "MALLOC_ARENA_MAX": "1",
        "NODE_COMPILE_CACHE": str(Path.home() / ".cache/owndesk/playwright"),
    }
    temporary = {name: value for name, value in defaults.items() if name not in os.environ}
    try:
        os.environ.update(temporary)
        return sync_playwright().start()
    finally:
        for name in temporary:
            os.environ.pop(name, None)


class SavedDownload:
    """The parts of a Playwright download that make sense for a file Chrome saved."""

    def __init__(self, path):
        self._path, self.suggested_filename = path, path.name

    def path(self):
        return self._path

    def save_as(self, target):
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self._path, target)

    def failure(self):
        return None


@contextmanager
def expect_download(page, predicate=None, *, timeout=30_000):
    """Replace Page.expect_download, which cannot see downloads that Chrome handles.

    Playwright could take them over, but would then rename every file and
    delete it on disconnect. Chrome keeps names, and works during a takeover."""
    def finished():
        return {path: path.stat().st_mtime_ns for path in downloads.glob("[!.]*")
                if path.suffix != ".crdownload"}

    before = finished()
    event = SimpleNamespace(value=None)
    yield event
    start = time.monotonic()
    while event.value is None:
        for path, changed in finished().items():
            saved = SavedDownload(path)
            if before.get(path) != changed and (predicate is None or predicate(saved)):
                event.value = saved
                return
        partial = next(downloads.glob("*.crdownload"), None)
        waited = time.monotonic() - start
        if waited > (max(60, timeout / 1000) if partial else timeout / 1000):
            raise DesktopChromeError(
                f"{partial.name} did not finish. Chrome may be asking about it, so check view()." if partial else
                f"No download appeared in {downloads} within {timeout / 1000:g} s.")
        page.wait_for_timeout(50)


def keep_awake(page):
    # A page behind another tab stops drawing, and a click on it would hang.
    with suppress(Exception):
        page.context.new_cdp_session(page).send("Emulation.setFocusEmulationEnabled", {"enabled": True})


def browser(*, temporary=False):
    global playwright
    if type(temporary) is not bool:
        raise TypeError("temporary must be a boolean")
    profile = lease_path.parent / "temporary-chrome" if temporary else chrome_profile
    app = "chrome-temp" if temporary else "chrome"
    chrome, page = browser_sessions.get(profile, (None, None))
    launched = False
    if playwright is None:
        # Start both processes together. Still verify Chrome's PID, profile,
        # endpoint, selected renderer and tab before handing the Page back.
        if chrome_process(profile) is None:
            launch(app, "about:blank", wait=0)
            launched = True
        playwright = start_playwright()
    from playwright.sync_api import Error, TimeoutError

    for attempt in range(2):
        ready_seconds = 2
        try:
            if chrome is None or not chrome.is_connected():
                page = None
                endpoint = chrome_endpoint(launched, profile=profile, app=app)
                launched = False
                chrome = playwright.chromium.connect_over_cdp(
                    endpoint, is_local=True, no_defaults=True, timeout=5000,
                )
                for context in chrome.contexts:
                    context.set_default_timeout(10_000)
                    context.set_default_navigation_timeout(30_000)
                    context.on("page", keep_awake)
                    for tab in context.pages:
                        keep_awake(tab)
            if page is None or page.is_closed() or page in crashed_pages:
                # A newly selected tab can still be loading its first DOM.
                # Allow the connection timeout here and fail faster on reuse.
                ready_seconds = 5
                if not chrome.contexts:
                    raise DesktopChromeError("Chrome has no available browser context. Retry browser().")
                context = chrome.contexts[0]
                page = next((tab for tab in context.pages
                             if not tab.is_closed() and tab not in crashed_pages), None)
                if page is None:
                    page = context.new_page()
                page.on("crash", crashed_pages.add)
            # A call into the renderer pumps queued close and crash events.
            page.locator(":root").wait_for(state="attached", timeout=ready_seconds * 1000)
            page.bring_to_front()
            if not chrome.is_connected() or page.is_closed() or page in crashed_pages:
                raise Error("The selected Chrome tab is no longer available.")
            browser_sessions[profile] = chrome, page
            return page
        except Error as error:
            if page is not None and chrome.is_connected() and not page.is_closed() and page not in crashed_pages:
                if isinstance(error, TimeoutError):
                    raise DesktopChromeError(
                        f"The selected Chrome tab did not respond within {ready_seconds} s. Retry browser()."
                    ) from error
                raise
            if attempt:
                raise


def check_display():
    if (not bound_display or os.environ.get("DISPLAY") != bound_display
            or os.environ.get("XAUTHORITY") != bound_authority):
        raise RuntimeError("The private desktop display is unavailable.")


def desktop_x11():
    # Keep this connection independent. Agent code can close PyAutoGUI's.
    global bound_client
    check_display()
    if bound_client is None:
        from Xlib.display import Display
        bound_client = Display(bound_display)
    return bound_client


def x11_property(connection, window, name, property_type):
    prop = window.get_full_property(connection.get_atom(name), property_type)
    return prop.value if prop is not None else ()


def window_title(connection, window):
    title = x11_property(connection, window, "_NET_WM_NAME", connection.get_atom("UTF8_STRING"))
    name = title or window.get_wm_name() or ""
    return name.decode("utf-8", errors="replace") if isinstance(name, bytes) else name


def desktop_clients(connection):
    from Xlib import Xatom

    root = connection.screen().root
    clients = x11_property(connection, root, "_NET_CLIENT_LIST", Xatom.WINDOW)
    active = x11_property(connection, root, "_NET_ACTIVE_WINDOW", Xatom.WINDOW)
    return root, clients, active[0] if active else None


def app_windows(connection):
    from Xlib import Xatom
    from Xlib.error import BadDrawable, BadWindow

    _, clients, focused = desktop_clients(connection)
    if not clients:
        return
    excluded = {connection.get_atom(name) for name in (
        "_NET_WM_WINDOW_TYPE_DESKTOP", "_NET_WM_WINDOW_TYPE_DOCK",
    )}
    for xid in sorted(clients, key=lambda xid: xid != focused):
        window = connection.create_resource_object("window", xid)
        with suppress(BadDrawable, BadWindow):
            kind = x11_property(connection, window, "_NET_WM_WINDOW_TYPE", Xatom.ATOM)
            if not excluded.intersection(kind):
                yield window, xid == focused


def window_lines(before=None, seen=""):
    from Xlib.error import BadDrawable, BadWindow

    connection = desktop_x11()
    root = connection.screen().root
    lines = {}
    for window, focused in app_windows(connection):
        xid = window.id
        if before is not None and xid in before and (not focused or before[xid]):
            continue
        if f"{xid:#010x}" in seen:
            continue
        try:
            _, app_class = window.get_wm_class() or ("", "?")
            name = window_title(connection, window)
            size = window.get_geometry()
            origin = root.translate_coords(window, 0, 0)
        except (BadDrawable, BadWindow):
            continue  # The window closed after the client list was read.
        line = (f"{xid:#010x} {json.dumps(app_class, ensure_ascii=False)} "
                f"{json.dumps(name, ensure_ascii=False)} "
                f"{size.width}x{size.height}{origin.x:+d}{origin.y:+d}")
        lines[xid] = f"{line} [focused]" if focused else line
    return lines


def windows():
    return "\n".join(window_lines().values()) or "No app windows."


def filter_ui_coordinates(connection, root, target, pid, bounds, focused, tree):
    from Xlib import X, Xatom
    from Xlib.error import BadDrawable, BadWindow

    path = []
    if focused and target.id in x11_property(connection, root, "_NET_ACTIVE_WINDOW", Xatom.WINDOW)[:1]:
        try:
            origin = root.translate_coords(target, 0, 0)
            size = target.get_geometry()
            if ((origin.x, origin.y, size.width, size.height) == bounds
                    and target.get_attributes().map_state == X.IsViewable):
                child = target
                while child != root:
                    parent = child.query_tree().parent
                    path.append((parent, child))
                    child = parent
        except (BadDrawable, BadWindow):
            path.clear()

    left, top, width, height = bounds
    frame = None
    if path:
        # Calc's embedded controls report screen positions relative to
        # the outer frame, while the GTK frame uses the X11 client origin.
        with suppress(BadWindow, BadDrawable):
            if "libreoffice-calc" in (target.get_wm_class() or ()):
                border = x11_property(connection, target, "_NET_FRAME_EXTENTS", Xatom.CARDINAL)
                if len(border) == 4:
                    frame = (left - border[0], top - border[2])

    @cache
    def popup_origin(window):
        if (window.get_wm_transient_for() == target
                or (window.get_attributes().override_redirect
                    and pid in x11_property(connection, window, "_NET_WM_PID", Xatom.CARDINAL)[:1])):
            origin = root.translate_coords(window, 0, 0)
            return (origin.x, origin.y)
        return None

    def visible(point, window_origin):
        if not path:
            return False
        x, y = point
        popup = window_origin is not None and tuple(window_origin) != (left, top)
        with suppress(BadWindow, BadDrawable):
            for parent, child in reversed(path):
                topmost = parent.translate_coords(root, x, y).child
                if topmost != child:
                    # Managed transients can be reparented inside a decoration frame.
                    if popup:
                        while topmost:
                            if popup_origin(topmost) == tuple(window_origin):
                                return True
                            topmost = topmost.translate_coords(root, x, y).child
                    return False
            return not popup and left <= x < left + width and top <= y < top + height
        return False

    lines = []
    obscured = False
    for label, point, window_origin in tree:
        if point:
            if frame and window_origin and tuple(window_origin) == frame:
                point = point[0] + left - frame[0], point[1] + top - frame[1]
                window_origin = (left, top)
            if visible(point, window_origin):
                label += f" ({point[0]}, {point[1]})"
            else:
                label += " -"
                obscured = True
        lines.append(label)
    if obscured or not focused:
        lines.insert(0, "Activate or uncover the target window and rerun ui() for click coordinates.")
    return "\n".join(lines) or "No accessible elements in the app window."


def open_windows():
    # Only identity and focus are needed before a call. Avoid five more
    # X11 round trips per window for details that may never be printed.
    with suppress(Exception):
        return {window.id: focused for window, focused in app_windows(desktop_x11())}
    return {}


def window_changes(before, seen):
    """Name new or newly focused windows unless the call already printed them."""
    if before:  # The first window on an empty desktop is no surprise.
        with suppress(Exception):
            changed = window_lines(before, seen)
            if changed:
                return "\n".join(["", "New or newly focused window:", *changed.values(), ""])
    return ""


def ui(window=None, max_lines=100):
    from Xlib import Xatom
    from Xlib.error import BadDrawable, BadWindow

    if type(max_lines) is not int or max_lines < 1:
        raise ValueError("max_lines must be a positive integer.")
    max_lines = min(max_lines, 250)
    if isinstance(window, str):
        window = int(window, 0)
    if window is not None and type(window) is not int:
        raise TypeError("window must be an X11 window ID.")

    connection = desktop_x11()
    root, clients, focused = desktop_clients(connection)
    xid = focused if window is None else window
    if xid not in clients:
        return "No matching app window."
    target = connection.create_resource_object("window", xid)
    try:
        pids = x11_property(connection, target, "_NET_WM_PID", Xatom.CARDINAL)
        title = window_title(connection, target)
        origin = root.translate_coords(target, 0, 0)
        size = target.get_geometry()
    except (BadDrawable, BadWindow):
        return "The app window closed."
    if not pids or not pids[0]:
        return "The app window does not report a process ID."
    screen = connection.screen()
    geometry = (origin.x, origin.y, screen.width_in_pixels, screen.height_in_pixels)
    bounds = (origin.x, origin.y, size.width, size.height)
    focused = xid == focused

    # Use the bus pinned by the desktop allocator even if Python code changed its environment.
    env = dict(os.environ, DBUS_SESSION_BUS_ADDRESS=bound_session_bus)
    env.pop("AT_SPI_BUS_ADDRESS", None)
    args = (pids[0], int(focused), *geometry, max_lines, title)
    try:
        result = subprocess.run(
            ["/usr/bin/python3", "-IB", SERVER_DIR / "accessibility.py", *map(str, args)],
            env=env, capture_output=True, encoding="utf-8", timeout=4.5,
        )
    except subprocess.TimeoutExpired:
        return "The accessibility tree timed out."
    if result.returncode:
        return "The accessibility tree is unavailable."
    tree = json.loads(result.stdout)
    if isinstance(tree, str):
        return tree
    return filter_ui_coordinates(connection, root, target, pids[0], bounds, focused, tree)


def desktop_command(*args, cwd=None, timeout=55):
    env = dict(os.environ)
    env.pop("AGENT_DESKTOP_ID", None)
    if lease:
        env["AGENT_DESKTOP_EXPECTED_LEASE"] = lease
        env["AGENT_DESKTOP_EXPECTED_DISPLAY"] = bound_display
    return subprocess.run([DESKTOP_CLI, *args], cwd=cwd, env=env, capture_output=True, timeout=timeout)


def checked(result):
    if result.returncode:
        raise RuntimeError(os.fsdecode(result.stderr).strip() or "Could not guard the private desktop.")


def join_service(group, unit):
    # Derive the sibling service from the authenticated manager, never
    # from caller-supplied paths. A write of zero moves only this process.
    if not group.startswith("0::/") or "\n" in group:
        return False
    parent = Path("/sys/fs/cgroup") / Path(group[4:]).parent
    if parent.name != "agent-desktops.slice" or ".." in parent.parts:
        return False
    (parent / unit / "cgroup.procs").write_text("0\n")
    return Path("/proc/self/cgroup").read_text().strip() == group.rsplit("/", 1)[0] + "/" + unit


def manager_confirms(runtime, unit):
    """Query live state over the same systemd connection as the allocator."""
    import socket
    release = SERVER_DIR.parent.name
    if not re.fullmatch("[0-9a-f]{7,40}", release):
        return False
    try:
        with socket.socket(socket.AF_UNIX) as conn:
            conn.settimeout(.2)
            conn.connect(str(runtime / f"owndesk-manager-{release}.sock"))
            pid, uid, _ = struct.unpack("3i", conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            group = Path(f"/proc/{pid}/cgroup").read_text().strip()
            if uid != os.getuid() or not group.endswith(f"/owndesk-manager-{release}.service"):
                return False
            conn.sendall(f"guard {bound_token}\n".encode())
            with conn.makefile("rb") as reply:
                if reply.readline(32) != b"+active\n":
                    return False
            return initialized or join_service(group, unit)
    except OSError:
        return False


def still_active():
    """Accept only a stable, active Openbox unit. Delegate transitions to _guard."""
    if not (fast_session and re.fullmatch(r"[0-9a-f]{12}", bound_token or "") and bound_thread
            and os.environ.get("T3CODE_THREAD_ID") == bound_thread
            and os.environ.get("AGENT_DESKTOP_TOKEN") == bound_token):
        return False
    runtime = lease_path.parent
    manager = runtime.parent
    unit = f"agent-desktop@{bound_token}.service"
    handoff = f"agent-desktop-handoff@{bound_token}.service"
    # Match the CLI lock order. A busy lock, pending job, prior handoff
    # or incomplete manager response takes the fully diagnostic path.
    try:
        with (bound_state / "input.lock").open("ab") as gate, (manager / "agent-desktops.lock").open("ab") as pool:
            # Only this desktop's lease changes. Independent guards can
            # coexist, while admission, takeover and stop remain exclusive.
            fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(pool, fcntl.LOCK_SH | fcntl.LOCK_NB)
            if (runtime / "last-handoff").exists() or (bound_state / "thread-id").read_text() != bound_thread + "\n":
                return False
            if (runtime / "display").read_text().splitlines() != [bound_display, bound_session_bus]:
                return False
            info = lease_path.stat()
            if (f"{info.st_dev}:{info.st_ino}" != lease
                    or not os.path.samestat(info, os.fstat(active_lease().fileno()))):
                return False
            if manager_confirms(manager, unit):
                os.utime(active_lease().fileno(), None)
                return True
            if not initialized:
                return False  # Only the CLI can do the initial migration without a manager.
            result = subprocess.run(
                ["/usr/bin/systemctl", "--user", "show", "-p", "Id,ActiveState,Job", unit, handoff],
                env={"XDG_RUNTIME_DIR": str(manager), "DBUS_SESSION_BUS_ADDRESS": f"unix:path={manager}/bus"},
                capture_output=True, timeout=5)
            if result.returncode:
                return False
            parts = result.stdout.decode().strip().split("\n\n")
            if len(parts) != 2:
                return False
            desktop, listener = [dict(line.split("=", 1) for line in part.splitlines()) for part in parts]
            if desktop != {"Id": unit, "ActiveState": "active", "Job": ""}:
                return False
            if listener.get("ActiveState") not in ("inactive", "failed"):
                return False
            if listener.get("Id") != handoff or listener.get("Job") != "":
                return False
            os.utime(active_lease().fileno(), None)
            return True
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False


def run_batch(code, send):
    global owned, batch_thread
    try:
        # The first guarded batch moves this worker into the desktop's cgroup.
        if not still_active():
            result = desktop_command("_guard", *(() if initialized else (str(os.getpid()),)))
            if result.returncode == 4:
                return {"stale": True}
            checked(result)
        send({"started": True})
        lease_file = active_lease()
        try:
            initialize_namespace()
            previous = (input_state() or set()) - owned
            if previous:
                # The owner may have gone away during a takeover. Clear
                # abandoned inputs before they affect the first new action.
                previous -= release_input(previous)
            before = open_windows()
            import threading
            batch_thread = threading.get_ident()
            try:
                reply = run_code(code)
            finally:
                batch_thread = None
            reply["text"] += window_changes(before, reply["text"])
            if reply["error"]:
                with suppress(Exception):
                    release_input()
            after = input_state()
            if after is None:
                reply["held"] = True
            else:
                if owned:
                    fcntl.lockf(lease_file, fcntl.LOCK_UN)
                owned = claim(after)
                # Another worker may have exited while this batch held
                # the lock, so it could not clean up the gesture itself.
                orphaned = owned & previous
                if orphaned:
                    release_input(orphaned)
                    owned -= orphaned
                reply["held"] = bool(owned)
            return reply
        finally:
            os.utime(lease_file.fileno(), None)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        return {"text": str(error), "images": [], "error": True}


def bounded_text(output):
    # Decode through chunk boundaries without holding a full page or tree
    # in both bytes and Unicode. Count omitted characters, preserving CRLF.
    output.seek(0)
    size = os.fstat(output.fileno()).st_size
    if size <= MAX_OUTPUT:
        return output.read(size).decode("utf-8", errors="replace")
    with TextIOWrapper(output, encoding="utf-8", errors="replace", newline="\n") as stream:
        head = stream.read(MAX_OUTPUT)
        tail = head
        omitted = 0
        keep = MAX_OUTPUT // 4
        while chunk := stream.read(16384):
            omitted += len(chunk)
            tail = (tail + chunk)[-keep:]
        if not omitted:
            return head
        return f"{head[:-keep]}\n[{omitted} characters omitted]\n{tail}"


def run_code(code):
    failed = False
    with TemporaryFile() as output, os.fdopen(os.dup(2)) as stderr:
        # Capture Python and subprocess output. The protocol has its own descriptors.
        os.dup2(output.fileno(), 1)
        os.dup2(output.fileno(), 2)
        try:
            exec(compile(code, "<python>", "exec"), namespace)
        except DesktopChromeError as error:
            failed = True
            print(error)
        except BaseException:
            failed = True
            traceback.print_exc()
        finally:
            try:
                sys.stdout.flush()
                sys.stderr.flush()
            finally:
                os.dup2(stderr.fileno(), 1)
                os.dup2(stderr.fileno(), 2)
        text = bounded_text(output)
    attached = images[:]
    images.clear()
    return {"text": text, "images": attached, "error": failed}


def read_pixels(root, x, y, width, height):
    from Xlib import X

    # The 24-bit TrueColor root stores one 0x00RRGGBB word per pixel.
    data = root.get_image(x, y, width, height, X.ZPixmap, 0xffffff).data
    if isinstance(data, str):
        data = data.encode("utf-8")
    return data, root.display.info.image_byte_order == X.LSBFirst


def grab(imageFilename=None, region=None):
    # PyScreeze's scrot path writes a temporary file in the agent's current directory.
    from PIL import Image, ImageGrab
    check_display()
    img = box = None
    if region:
        x, y, w, h = region
        box = (x, y, x + w, y + h)
        # Pillow reads the entire screen before cropping. Xlib wins on
        # small controls but repeatedly copies its buffer for larger replies.
        if all(isinstance(n, int) for n in region) and 0 < w * h <= 32_768:
            root = desktop_x11().screen().root
            size = root.get_geometry()
            if 0 <= x < x + w <= size.width and 0 <= y < y + h <= size.height:
                data, little = read_pixels(root, x, y, w, h)
                img = Image.frombytes("RGB", (w, h), data, "raw", "BGRX" if little else "XRGB")
    if img is None:
        img = ImageGrab.grab(bbox=box, xdisplay=bound_display)
    if imageFilename:
        img.save(imageFilename)
    return img


def pixel(x, y):
    from pyscreeze import RGB

    root = desktop_x11().screen().root
    size = root.get_geometry()
    # Preserve Pillow's negative indexing, float truncation and bounds checks.
    x = range(size.width)[int(x) if isinstance(x, float) else x]
    y = range(size.height)[int(y) if isinstance(y, float) else y]
    data, little = read_pixels(root, x, y, 1, 1)
    rgb = int.from_bytes(data, "little" if little else "big")
    return RGB(rgb >> 16 & 255, rgb >> 8 & 255, rgb & 255)


def typing_mode():
    try:
        client = desktop_x11()
        _, _, active = desktop_clients(client)
        if active:
            window = client.create_resource_object("window", active)
            names = {name.lower() for name in window.get_wm_class() or ()}
            if "galculator" in names:
                return "buttons"
            if fast_session and names.intersection({
                    "mousepad", "org.xfce.mousepad", "gedit", "code",
                    "google-chrome", "chromium", "chromium-browser", "firefox"}):
                return "text"
    except Exception:
        pass  # A closing window must not disable conservative pacing.
    return "default"


button_times = {}


def paced_keys(keys, interval=0):
    mode = typing_mode()
    previous = None
    for key in keys:
        if mode == "buttons":
            # Galculator animates each button independently. It can drop the
            # second 1 in 101, or the second 7 in 7 * 7 across two calls.
            wait = button_times.get(key, 0) + .15 - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            button_times[key] = time.monotonic()
        elif key == previous:
            time.sleep(max(0, (.005 if mode == "text" else .15) - interval))
        yield key
        previous = key


def settle_paste(names, paused):
    # X can deliver Ctrl+S while the editor is still waiting for clipboard
    # data from another application. Allow time only after a paste.
    if tuple(str(n).lower() for n in names) in (
            ("ctrl", "v"), ("ctrl", "shift", "v"), ("shift", "insert")):
        time.sleep(max(0, .24 - paused))


def focus_belongs_to(client, target):
    # GTK can transfer X input focus from a top-level window to a child
    # after mapping it. Accept only the same foreground window or its tree.
    focus = client.get_input_focus().focus
    root = client.screen().root
    for _ in range(32):
        if not hasattr(focus, "id") or focus == root:
            break
        if focus.id == target:
            return True
        focus = focus.query_tree().parent
    return False


def settle_launch(shortcut):
    # A newly mapped editor can advertise its title before finishing
    # cursor restoration. The first navigation shortcut may be lost or
    # undone. Do not delay subsequent shortcuts or replay any input.
    global first_launch_input
    if not first_launch_input:
        return
    # A page can report a focused field before the browser finishes
    # transferring X input. Check the same foreground tree for text too.
    if shortcut or first_launch_input == "browser":
        client = desktop_x11()
        target = desktop_clients(client)[2]
        time.sleep(.05)
        if not target or desktop_clients(client)[2] != target or not focus_belongs_to(client, target):
            raise RuntimeError("Focus changed after launch. Check the active window before sending keys.")
    first_launch_input = False


def drag(x1, y1, x2, y2):
    """Drag between screen coordinates, slowing down over the drop target."""
    check_display()
    mouse = namespace["pyautogui"]
    mouse.mouseDown(x1, y1)
    try:
        # A short dragTo jumps straight to release. Give the app motion
        # events over the target so it can accept the drop first.
        for step in range(1, 6):
            progress = mouse.easeOutQuart(step / 5)
            mouse.moveTo(*mouse.getPointOnLine(x1, y1, x2, y2, progress), _pause=False)
            time.sleep(.012)
    finally:
        mouse.mouseUp()


def key(*names):
    """Tap a shortcut, for example key("ctrl", "s"). No held modifiers."""
    if not names or not all(isinstance(name, str) and name for name in names):
        raise ValueError("Pass one or more nonempty key names.")
    names = tuple("ctrl" if name.lower() == "control" else name for name in names)
    settle_launch(len(names) > 1)
    if not fast_session or not send_keys([names]):
        gui = namespace["pyautogui"]
        # PyAutoGUI silently skips unknown modifiers and sends the other keys.
        for name in names:
            if not gui.isValidKey(name if len(name) == 1 else name.lower()):
                raise ValueError(f"Unknown key {name!r}. Use separate names, e.g. key('ctrl', 's').")
        gui.hotkey(*names)
    else:
        settle_paste(names, .005)


def type_text(text):
    """Use the guarded clipboard for text the current layout cannot type."""
    if not isinstance(text, str):
        raise TypeError("type_text expects a string.")
    if not text:
        return
    settle_launch(False)
    controls = {"\t": "tab", "\n": "enter", "\r": "enter", "\b": "backspace"}
    # A Windows line ending should press Return just once.
    keys = text.replace("\r\n", "\n")
    if not text.isascii() or not send_keys([(controls.get(char, char),) for char in keys]):
        return namespace["paste_text"](text)


def send_keys(chords):
    # Use the existing private X connection. Preflight the entire sequence
    # before sending anything, so fallback can never replay a partial edit.
    from Xlib import X, XK
    from Xlib.ext.xtest import fake_input

    aliases = {"ctrl": "Control_L", "shift": "Shift_L", "alt": "Alt_L",
               "win": "Super_L", "enter": "Return", "return": "Return",
               "space": "space", "tab": "Tab", "backspace": "BackSpace",
               "esc": "Escape", "delete": "Delete", "end": "End", "home": "Home",
               "up": "Up", "down": "Down", "left": "Left", "right": "Right"}
    client = desktop_x11()
    root = client.screen().root
    screen = client.screen()
    mapping = {}
    for chord in chords:
        if chord in mapping:
            continue
        codes = []
        for name in chord:
            symbol = ord(name) if len(name) == 1 else XK.string_to_keysym(aliases.get(name.lower(), ""))
            if not symbol:
                return False
            code = client.keysym_to_keycode(symbol)
            if not code:
                return False
            # Consult the keymap for individual characters. For example,
            # '<' can have its own key, where pressing Shift produces '>'.
            if client.keycode_to_keysym(code, 0) != symbol:
                if len(chord) != 1 or client.keycode_to_keysym(code, 1) != symbol:
                    return False
                codes.append(client.keysym_to_keycode(XK.XK_Shift_L))
            codes.append(code)
        mapping[chord] = codes
    # A shortcut such as Ctrl+S cannot repeat a text key.
    if all(len(chord) == 1 for chord in chords):
        chords = paced_keys(chords)
    for chord in chords:
        codes = mapping[chord]
        point = root.query_pointer()
        if (point.root_x in (0, screen.width_in_pixels - 1)
                and point.root_y in (0, screen.height_in_pixels - 1)):
            raise RuntimeError("Pointer at fail-safe corner. Move it before sending keys.")
        pressed = []
        try:
            for code in codes:
                fake_input(client, X.KeyPress, code)
                pressed.append(code)
        finally:
            for code in reversed(pressed):
                fake_input(client, X.KeyRelease, code)
            client.flush()
    # The next fail-safe query already waits for the preceding keystroke.
    client.sync()
    time.sleep(.005 if fast_session else .04)
    return True


def steady_typing(module):
    typewrite = module.typewrite

    def write(message, interval=0.0, _pause=True):
        if message:
            settle_launch(False)
        chords = ((key,) for key in message)
        for chord in paced_keys(chords, interval):
            typewrite(chord, interval=interval, _pause=False)
        module._handlePause(_pause)

    return write


def paced_hotkey(module):
    hotkey = module.hotkey

    def tap(*names, **kwargs):
        settle_launch(len(names) > 1)
        result = hotkey(*names, **kwargs)
        if kwargs.get("_pause", True) and module.PAUSE:
            settle_paste(names, module.PAUSE)
        return result

    return tap


def input_modules():
    # Window lists and Playwright don't need Tk, MouseInfo or Pillow. Defer
    # the actual modules, including explicit imports and writable attributes.
    from importlib import util
    from importlib.machinery import SourceFileLoader

    class Input(SourceFileLoader):
        def exec_module(self, module):
            # PyAutoGUI constructs a persistent X connection at import. Bind
            # it to this worker even if earlier code changed the environment.
            keys = dict(DISPLAY=bound_display, XAUTHORITY=bound_authority)
            saved = {key: os.environ.get(key) for key in keys}
            try:
                os.environ.update(keys)
                super().exec_module(module)
            finally:
                for key, value in saved.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value
            module.screenshot, module.pixel = grab, pixel
            if module.__name__ == "pyautogui":
                # PyAutoGUI otherwise sleeps 100 ms after every action, even
                # within a batch. Keep a short, caller-adjustable pause. Slow
                # controls can still use interval or set pyautogui.PAUSE.
                module.PAUSE = 0.005 if fast_session else 0.04
                if fast_session:
                    module.hotkey = paced_hotkey(module)
                module.write = module.typewrite = steady_typing(module)

    for name in ("pyscreeze", "pyautogui"):
        spec = util.find_spec(name)
        spec.loader = util.LazyLoader(Input(name, spec.origin))
        module = util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules["pyautogui"]


def initialize_namespace():
    global initialized
    if not initialized:
        pyautogui = input_modules()

        previous_frame = None

        def view(wait=0.5, change_timeout=0):
            from PIL import Image
            nonlocal previous_frame
            time.sleep(wait)
            deadline = time.monotonic() + change_timeout
            # Reuse the lossless attachment. Only an explicit wait for change
            # needs a raw pixel copy, and only for the duration of this call.
            previous = None
            if change_timeout > 0 and previous_frame is not None:
                with Image.open(BytesIO(previous_frame)) as old:
                    previous = old.mode, old.size, old.tobytes()
            while True:
                img = grab()
                remaining = deadline - time.monotonic()
                if remaining <= 0 or previous is None or (img.mode, img.size, img.tobytes()) != previous:
                    previous_frame = png(img)
                    display(previous_frame)
                    return img
                time.sleep(min(0.1, remaining))

        def paste_text(text):
            check_display()
            result = subprocess.run(
                ["/usr/bin/python3", SERVER_DIR.parent / "lib/text.py", "paste"],
                env=os.environ.copy(), input=text.encode(), capture_output=True,
            )
            checked(result)

        namespace.update(
            __name__="__main__", pyautogui=pyautogui, time=time, subprocess=subprocess,
            log=print, screenshot=grab, display=display,
            launch=launch, view=view, paste_text=paste_text, key=key, type_text=type_text, drag=drag,
            browser=browser, windows=windows, ui=ui, downloads=downloads,
        )
        initialized = True


@cache
def active_lease():
    return lease_path.open("r+b")


def claim(codes):
    # Batch execution is exclusive, but an unfinished drag can span calls.
    # Each owner locks one byte range per held input on the existing lease.
    # No data is written. A worker exit releases its ranges automatically.
    available = set()
    for code in codes:
        with suppress(BlockingIOError):
            fcntl.lockf(active_lease(), fcntl.LOCK_EX | fcntl.LOCK_NB, 1, code)
            available.add(code)
    return available


def held_inputs(connection):
    # X keycodes start at 8. Buttons 1–3 have distinct codes below that range.
    from Xlib import X
    buttons = connection.screen().root.query_pointer().mask
    down = {i for i, flag in enumerate((X.Button1Mask, X.Button2Mask, X.Button3Mask), 1) if buttons & flag}
    for index, bits in enumerate(connection.query_keymap()):
        if bits:
            down.update(index * 8 + bit for bit in range(8) if bits >> bit & 1)
    return down


def input_state():
    # A failed script can close the worker's own X connection.
    with suppress(Exception):
        return held_inputs(desktop_x11())
    return None


def release_input(only=None):
    """Release the keys and mouse buttons a stopped batch left held down."""
    from Xlib import X
    from Xlib.display import Display
    from Xlib.ext.xtest import fake_input

    # Failed code can leave the environment pointing at a different desktop.
    # Release only the keys on the screen that the worker originally acquired.
    for key, value in (("DISPLAY", bound_display), ("XAUTHORITY", bound_authority)):
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    # A failed script might also have closed its PyAutoGUI connection.
    check_display()
    with closing(Display(bound_display)) as connection:
        # A restart can reuse both the display number and authority path.
        # Check the lease after connecting, so we cannot reconnect to a new
        # server between the identity check and releasing its input.
        if not lease or lease_path is None:
            return set()
        try:
            current = lease_path.stat()
        except FileNotFoundError:
            return set()
        if f"{current.st_dev}:{current.st_ino}" != lease:
            return set()
        down = held_inputs(connection)
        if only is not None:
            down.intersection_update(only)
        released = claim(down)
        for code in sorted(released, reverse=True):
            fake_input(connection, X.KeyRelease if code >= 8 else X.ButtonRelease, code)
            fcntl.lockf(active_lease(), fcntl.LOCK_UN, 1, code)
        connection.sync()
        return released


def confine_signals():
    """Let agent code signal only the processes this worker started.

    Every desktop runs as the same user, so a stray kill could reach another
    agent's apps. Needs Landlock ABI 6 (Linux 6.12). Older kernels go without."""
    import ctypes
    create, restrict, no_new_privs, scope_signal = 444, 446, 38, 2
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.syscall(create, None, ctypes.c_size_t(0), 1) < 6:
        return
    rules = struct.pack("QQQ", 0, 0, scope_signal)
    ruleset = libc.syscall(create, rules, ctypes.c_size_t(len(rules)), 0)
    if ruleset < 0 or libc.prctl(no_new_privs, 1, 0, 0, 0) or libc.syscall(restrict, ruleset, 0):
        sys.exit(f"Could not confine signals: {os.strerror(ctypes.get_errno())}")
    os.close(ruleset)


def main():
    if sys.argv[1:] == ["release"]:
        # Cancellation can race the guard or its acknowledgement. The front
        # still holds the batch lock, so recheck control before sending X events.
        if desktop_command("_guard", timeout=3).returncode == 0:
            release_input()
        return
    confine_signals()
    requests = os.fdopen(os.dup(0), "rb")
    replies = os.fdopen(os.dup(1), "wb")
    with open(os.devnull, "rb") as no_input:
        os.dup2(no_input.fileno(), 0)
    # Stray output between batches goes to the front's log, not the protocol.
    os.dup2(2, 1)

    def send(message):
        if message.get("images"):
            # Base64 contains no JSON escapes. Stream one image at a time
            # without making an intermediate string or a full-size join.
            frames = message.pop("images")
            replies.write(b'{"images":[')
            for i, frame in enumerate(frames):
                replies.write(b',"' if i else b'"')
                replies.write(b64encode(frame))
                replies.write(b'"')
            replies.write(b'],')
            replies.write(json.dumps(message).encode()[1:] + b"\n")
        else:
            replies.write(json.dumps(message).encode() + b"\n")
        replies.flush()

    try:
        for line in requests:
            reply = run_batch(json.loads(line)["code"], send)
            send(reply)
            if reply.get("stale"):
                break
            # Don't pin the request or base64 images while waiting for work.
            del line, reply
    finally:
        if playwright is not None:
            playwright.stop()


if __name__ == "__main__":
    main()
