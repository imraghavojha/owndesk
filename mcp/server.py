import asyncio
import fcntl
import json
import math
import os
import re
import stat
import subprocess
import sys
import time
import traceback
from base64 import b64encode
from concurrent.futures import Future
from contextlib import contextmanager, suppress
from functools import cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from queue import SimpleQueue
from tempfile import TemporaryFile
from weakref import WeakSet

import anyio
from anyio.from_thread import start_blocking_portal
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import CallToolResult, ImageContent, TextContent, Tool
from PIL import Image

server = Server("pyautogui")
namespace = {}
MAX_OUTPUT = 40_000
images = []
initialized = False
SERVER_DIR = Path(__file__).resolve().parent
DESKTOP_CLI = SERVER_DIR.parent / "bin/agent-desktop"
lease = None
lease_path = None
bound_display = None
bound_session_bus = None
disconnected = False
thread_id = os.environ.get("T3CODE_THREAD_ID")
batches = SimpleQueue()
playwright = chrome = page = None
crashed_pages = WeakSet()
chrome_profile = None


class DesktopChromeError(RuntimeError):
    pass


def display(img):
    if isinstance(img, Image.Image):
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        img = buffer.getvalue()
    if not isinstance(img, bytes) or not img.startswith(b"\x89PNG\r\n\x1a\n"):
        raise TypeError("display() expects a PIL image or PNG bytes")
    images.append(
        ImageContent(type="image", mimeType="image/png", data=b64encode(img).decode("ascii"))
    )


def launch(*argv, wait=15):
    if not math.isfinite(wait) or wait < 0:
        raise ValueError("wait must be a finite, nonnegative number of seconds.")
    before = window_lines() if wait else {}
    result = desktop_command("_launch", *argv, cwd=Path.home())
    checked(result)
    if not wait:
        return

    match = subprocess.run(
        ["/usr/bin/python3", "-IB", SERVER_DIR.parent / "lib/apps.py", "wait-window",
         argv[0], str(int(result.stdout)), str(wait), *(f"{xid:#010x}" for xid in before)],
        capture_output=True,
    )
    if match.returncode != 124:
        checked(match)
        line = window_lines().get(int(match.stdout, 16))
        if line is not None:
            return line
    return f"{windows()}\nNo new app window appeared within {wait:g} seconds."


def chrome_process():
    lock = chrome_profile / "SingletonLock"
    try:
        pid = lock.readlink().name.rsplit("-", 1)[-1]
        started = lock.lstat().st_mtime_ns
        if pid.isascii() and pid.isdecimal():
            proc = Path("/proc") / pid
            # Chrome can rewrite argv into a single, space-delimited title.
            args = b" " + (proc / "cmdline").read_bytes().replace(b"\0", b" ") + b" "
            profile_arg = os.fsencode(f" --user-data-dir={chrome_profile} ")
            if (profile_arg in args
                    and (proc / "cgroup").read_bytes() == Path("/proc/self/cgroup").read_bytes()):
                return pid, started, b" --remote-debugging-port=0 " in args
    except FileNotFoundError:
        pass
    return None


def read_chrome_endpoint(started):
    # Chrome can leave this file behind when it exits. The lock is per launch.
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with suppress(OSError), os.fdopen(os.open(chrome_profile / "DevToolsActivePort", flags), "rb") as endpoint:
        info = os.fstat(endpoint.fileno())
        if stat.S_ISREG(info.st_mode) and info.st_mtime_ns >= started:
            match = re.fullmatch(rb"([0-9]{1,5})\n(/devtools/browser/[0-9a-f-]{36})\n?", endpoint.read(128))
            if match and 0 < (port := int(match[1])) <= 65535:
                return f"ws://127.0.0.1:{port}{match[2].decode('ascii')}"
    return None


def chrome_endpoint():
    launched = False
    deadline = time.monotonic() + 45
    while True:
        process = chrome_process()
        if process:
            _, started, debugging = process
            if not debugging:
                raise DesktopChromeError("Close Chrome and reopen it with launch('chrome') to enable browser().")
            endpoint = read_chrome_endpoint(started)
            if endpoint and chrome_process() == process:
                return endpoint
        elif not launched:
            launch("chrome", "about:blank", wait=0)
            launched = True
        if time.monotonic() >= deadline:
            raise DesktopChromeError("Chrome did not publish a debug endpoint within 45 s. Retry browser().")
        time.sleep(0.05)


def browser():
    global playwright, chrome, page
    from playwright.sync_api import Error, TimeoutError, sync_playwright

    for attempt in range(2):
        try:
            if chrome is None or not chrome.is_connected():
                page = None
                endpoint = chrome_endpoint()
                if playwright is None:
                    playwright = sync_playwright().start()
                chrome = playwright.chromium.connect_over_cdp(
                    endpoint, is_local=True, no_defaults=True, timeout=5000,
                )
            if page is None or page.is_closed() or page in crashed_pages:
                if not chrome.contexts:
                    raise DesktopChromeError("Chrome has no available browser context. Retry browser().")
                context = chrome.contexts[0]
                page = next((tab for tab in context.pages
                             if not tab.is_closed() and tab not in crashed_pages), None)
                if page is None:
                    page = context.new_page()
                page.on("crash", crashed_pages.add)
            # A call into the renderer pumps queued close and crash events.
            page.locator(":root").wait_for(state="attached", timeout=2000)
            page.bring_to_front()
            if not chrome.is_connected() or page.is_closed() or page in crashed_pages:
                raise Error("The selected Chrome tab is no longer available.")
            return page
        except Error as error:
            if page is not None and chrome.is_connected() and not page.is_closed() and page not in crashed_pages:
                if isinstance(error, TimeoutError):
                    raise DesktopChromeError("The selected Chrome tab did not respond within 2 s. Retry browser().") from error
                raise
            if attempt:
                raise


def stop_browser():
    global playwright, chrome, page
    if playwright is not None:
        playwright.stop()
        playwright = chrome = page = None


@contextmanager
def desktop_x11():
    from Xlib.display import Display

    if not bound_display or os.environ.get("DISPLAY") != bound_display:
        raise RuntimeError("The private desktop display is unavailable.")
    connection = Display(bound_display)
    try:
        yield connection
    finally:
        connection.close()


def x11_property(connection, window, name, property_type):
    prop = window.get_full_property(connection.intern_atom(name), property_type)
    return prop.value if prop is not None else ()


def window_title(connection, window):
    title = x11_property(connection, window, "_NET_WM_NAME", connection.intern_atom("UTF8_STRING"))
    name = title or window.get_wm_name() or ""
    return name.decode("utf-8", errors="replace") if isinstance(name, bytes) else name


def desktop_clients(connection):
    from Xlib import Xatom

    root = connection.screen().root
    clients = x11_property(connection, root, "_NET_CLIENT_LIST", Xatom.WINDOW)
    active = x11_property(connection, root, "_NET_ACTIVE_WINDOW", Xatom.WINDOW)
    return root, clients, active[0] if active else None


def window_lines():
    from Xlib import Xatom
    from Xlib.error import BadDrawable, BadWindow

    with desktop_x11() as connection:
        root, clients, focused = desktop_clients(connection)
        excluded = {connection.intern_atom(name) for name in (
            "_NET_WM_WINDOW_TYPE_DESKTOP", "_NET_WM_WINDOW_TYPE_DOCK",
        )}
        lines = {}
        for xid in sorted(clients, key=lambda xid: xid != focused):
            window = connection.create_resource_object("window", xid)
            try:
                kind = x11_property(connection, window, "_NET_WM_WINDOW_TYPE", Xatom.ATOM)
                if excluded.intersection(kind):
                    continue
                _, app_class = window.get_wm_class() or ("", "?")
                name = window_title(connection, window)
                size = window.get_geometry()
                origin = root.translate_coords(window, 0, 0)
            except (BadDrawable, BadWindow):
                # The window closed after the client list was read.
                continue
            line = (f"{xid:#010x} {json.dumps(app_class, ensure_ascii=False)} "
                    f"{json.dumps(name, ensure_ascii=False)} "
                    f"{size.width}x{size.height}{origin.x:+d}{origin.y:+d}")
            lines[xid] = f"{line} [focused]" if xid == focused else line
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
            if visible(point, window_origin):
                label += f" ({point[0]}, {point[1]})"
            else:
                label += " -"
                obscured = True
        lines.append(label)
    if obscured or not focused:
        lines.insert(0, "Activate or uncover the target window and rerun ui() for click coordinates.")
    return "\n".join(lines) or "No accessible elements in the app window."


def ui(window=None, max_lines=100):
    from Xlib import Xatom
    from Xlib.error import BadDrawable, BadWindow

    if type(max_lines) is not int or not 1 <= max_lines <= 250:
        raise ValueError("max_lines must be an integer from 1 through 250.")
    if isinstance(window, str):
        window = int(window, 0)
    if window is not None and type(window) is not int:
        raise TypeError("window must be an X11 window ID.")

    with desktop_x11() as connection:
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
                env=env, capture_output=True, encoding="utf-8", timeout=3,
            )
        except subprocess.TimeoutExpired:
            return "The accessibility tree timed out."
        if result.returncode:
            return "The accessibility tree is unavailable."
        tree = json.loads(result.stdout)
        if isinstance(tree, str):
            return tree
        return filter_ui_coordinates(connection, root, target, pids[0], bounds, focused, tree)


@server.list_tools()
async def list_tools():
    return [Tool(
        name="python",
        description=(
            "Run Python on this thread's private desktop. Variables persist for this connection. "
            "Use browser() for a Playwright Page in private Chrome, or log(windows()) and log(ui()) "
            "to read a native window. view() attaches a screenshot. Use pyautogui for input, "
            "paste_text(text) for UTF-8, and log(launch(*argv, wait=15)) for the new window. "
            "Use wait=0 for commands without a window. screenshot() returns "
            "a PIL image and display(img) attaches it. Finish GUI actions in this call. "
            "Use the shell CLI for recording, takeover or stop.\n"
            "Read pyautogui.pixel(x, y) or screenshot().getpixel((x, y)) to check a state like "
            "an LED blink without returning an image."
        ),
        inputSchema={
            "type": "object",
            "properties": {"code": {"type": "string"}},
            "required": ["code"],
            "additionalProperties": False,
        },
    )]


def batch_lock():
    if not thread_id or not thread_id.strip() or any(
        ord(char) < 32 or ord(char) == 127 or char == "$" for char in thread_id
    ) or thread_id == "%T3CODE_THREAD_ID%" or os.environ.get("T3CODE_THREAD_ID") != thread_id:
        raise RuntimeError("A resolved, unchanged T3CODE_THREAD_ID is required.")
    if os.environ.get("AGENT_DESKTOP_ID", thread_id) != thread_id:
        raise RuntimeError("AGENT_DESKTOP_ID does not match T3CODE_THREAD_ID.")
    token = sha256(os.fsencode(thread_id)).hexdigest()[:12]
    state = Path.home() / ".local/state/agent-desktop" / token
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    return os.fdopen(os.open(state / "batch.lock", os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600), "rb")


def desktop_command(*args, cwd=None):
    env = dict(os.environ)
    env.pop("AGENT_DESKTOP_ID", None)
    if lease:
        env["AGENT_DESKTOP_EXPECTED_LEASE"] = lease
        env["AGENT_DESKTOP_EXPECTED_DISPLAY"] = bound_display
    return subprocess.run([DESKTOP_CLI, *args], cwd=cwd, env=env, capture_output=True, timeout=55)


def checked(result):
    if result.returncode:
        raise RuntimeError(os.fsdecode(result.stderr).strip() or "Could not guard the private desktop.")


def attach_desktop():
    global lease, lease_path, bound_display, chrome_profile, bound_session_bus
    result = desktop_command("_env")
    checked(result)
    values = dict(item.split(b"=", 1) for item in result.stdout.split(b"\0") if item)
    lease = os.fsdecode(values[b"AGENT_DESKTOP_LEASE_ID"])
    lease_path = Path(os.fsdecode(values[b"XDG_RUNTIME_DIR"])).parent / "lease"
    bound_display = os.fsdecode(values[b"DISPLAY"])
    chrome_profile = Path(os.fsdecode(values[b"XDG_CONFIG_HOME"])).parent / "chrome"
    bound_session_bus = os.fsdecode(values[b"DBUS_SESSION_BUS_ADDRESS"])
    # Use the allocator's environment, including removals of inherited GUI settings.
    for name in os.environb.keys() - values.keys():
        del os.environb[name]
    for name, value in values.items():
        if name not in (b"_", b"SHLVL", b"PWD", b"OLDPWD"):
            os.environb[name] = value


def guard_desktop():
    global disconnected
    if disconnected:
        raise RuntimeError("The private desktop lease changed. Reconnect MCP.")
    if lease is None:
        attach_desktop()
    join = () if initialized else (str(os.getpid()),)
    result = desktop_command("_guard", *join)
    if result.returncode == 4:
        disconnected = True
        for name in ("pyautogui._pyautogui_x11", "mouseinfo"):
            module = sys.modules.get(name)
            if module is not None:
                with suppress(Exception):
                    module._display.close()
        namespace.clear()
        stop_browser()
    checked(result)


@server.call_tool()
async def call_tool(name, arguments):
    if name != "python":
        raise ValueError(f"Unknown tool: {name}")
    future = Future()
    batches.put((future, arguments))
    return await asyncio.wrap_future(future)


def run_batch(arguments):
    try:
        with batch_lock() as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError("The desktop is busy. Retry after the current batch or takeover.") from None
            guard_desktop()
            with lease_path.open("rb") as lease_file:
                try:
                    initialize_namespace()
                    return run_code(arguments)
                finally:
                    os.utime(lease_file.fileno(), None)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        return CallToolResult(content=[TextContent(type="text", text=str(error))], isError=True)


def run_code(arguments):
    failed = False
    with TemporaryFile() as output, os.fdopen(os.dup(2)) as stderr:
        # Capture Python and subprocess output. The MCP transport has its own descriptors.
        os.dup2(output.fileno(), 1)
        os.dup2(output.fileno(), 2)
        try:
            exec(compile(arguments["code"], "<python>", "exec"), namespace)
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
        output.seek(0)
        text = output.read().decode("utf-8", errors="replace")
    if len(text) > MAX_OUTPUT:
        # An accidental page or tree dump would otherwise fill the model's context.
        omitted = len(text) - MAX_OUTPUT
        text = f"{text[:MAX_OUTPUT * 3 // 4]}\n[{omitted} characters omitted]\n{text[-MAX_OUTPUT // 4:]}"
    content = [TextContent(type="text", text=text)] if text else []
    content.extend(images)
    images.clear()
    return CallToolResult(content=content, isError=failed)


def initialize_namespace():
    global initialized
    if not initialized:
        import pyautogui

        previous_frame = None

        def view(wait=0.5, change_timeout=0):
            nonlocal previous_frame
            time.sleep(wait)
            deadline = time.monotonic() + change_timeout
            while True:
                img = pyautogui.screenshot()
                frame = (img.mode, img.size, img.tobytes())
                remaining = deadline - time.monotonic()
                if frame != previous_frame or remaining <= 0:
                    display(img)
                    previous_frame = frame
                    return img
                time.sleep(min(0.1, remaining))

        def paste_text(text):
            result = subprocess.run(
                ["/usr/bin/python3", SERVER_DIR.parent / "lib/text.py", "paste", text],
                capture_output=True,
            )
            checked(result)

        namespace.update(
            __name__="__main__", pyautogui=pyautogui, time=time,
            log=print, screenshot=pyautogui.screenshot, display=display,
            launch=launch, view=view, paste_text=paste_text,
            browser=browser, windows=windows, ui=ui,
        )
        initialized = True


async def main():
    with (
        os.fdopen(os.dup(0), encoding="utf-8") as reader,
        os.fdopen(os.dup(1), "w", encoding="utf-8") as writer,
        open(os.devnull) as no_input,
    ):
        os.dup2(no_input.fileno(), 0)
        os.dup2(2, 1)
        async with stdio_server(anyio.wrap_file(reader), anyio.wrap_file(writer)) as (incoming, outgoing):
            await server.run(incoming, outgoing, server.create_initialization_options())


if __name__ == "__main__":
    # Run batches and sync Playwright on the main thread. MCP can process
    # traffic independently, and only a finished batch releases its lock.
    with start_blocking_portal() as portal:
        transport = portal.start_task_soon(main)
        transport.add_done_callback(lambda _: batches.put(None))
        try:
            while (batch := batches.get()) is not None:
                future, arguments = batch
                if future.set_running_or_notify_cancel():
                    try:
                        future.set_result(run_batch(arguments))
                    except BaseException as error:
                        future.set_exception(error)
            transport.result()
        finally:
            stop_browser()
