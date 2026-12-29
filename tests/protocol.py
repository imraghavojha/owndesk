import asyncio
import fcntl
import json
from hashlib import sha256
import signal
from base64 import b64decode
from contextlib import asynccontextmanager, closing, contextmanager
from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
import time
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

# The official SDK is the independent client. Keep it off both product processes' paths.
# Use the original SDK files on older installs, so a second copy of identical
# extension modules cannot inflate the baseline front's proportional memory.
sys.path.append(str(Path(__file__).resolve().parent / ".venv/client"))
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError
from mcp.types import CancelledNotification, CancelledNotificationParams, ClientNotification
from PIL import Image
from Xlib import X
from Xlib.display import Display

ROOT = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def client(server, thread, *, desktop_scope=False, **extra):
    env = dict(os.environ, T3CODE_THREAD_ID=thread, **extra)
    env.pop("AGENT_DESKTOP_ID", None)
    command = [sys.executable, "-Bu", str(server)]
    if desktop_scope:
        # Charge MCP startup to the same test pool as the desktop. Moving
        # a running PID would leave its earlier allocations outside it.
        command[:0] = ["systemd-run", "--user", "--quiet", "--scope", "--slice=agent-desktops.slice", "--"]
    params = StdioServerParameters(command=command[0], args=command[1:], env=env)
    async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
        await session.initialize()
        yield session


async def call(session, code, *, error=False):
    result = await session.call_tool("python", {"code": code})
    assert result.isError == error, [b.text for b in result.content if b.type == "text"]
    return result.content


def png(block):
    assert block.type == "image" and block.mimeType == "image/png"
    frame = Image.open(BytesIO(b64decode(block.data, validate=True)))
    assert frame.format == "PNG" and frame.size == (1280, 800)
    frame.load()
    return frame


RESTARTED = "The desktop was restarted. Open apps and Python variables were reset."


@contextmanager
def viewer_input(connection):
    """Hold viewer input independently of any worker or Python batch."""
    from Xlib import XK
    from Xlib.ext.xtest import fake_input

    shift = connection.keysym_to_keycode(XK.string_to_keysym("Shift_L"))
    def held():
        mask = connection.screen().root.query_pointer().mask
        return bool(mask & X.ShiftMask), bool(mask & X.Button1Mask)

    try:
        fake_input(connection, X.KeyPress, shift)
        fake_input(connection, X.ButtonPress, 1)
        connection.sync()
        assert held() == (True, True)
        yield held
    finally:
        fake_input(connection, X.ButtonRelease, 1)
        fake_input(connection, X.KeyRelease, shift)
        connection.sync()


def gone(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


async def protocol(tmp):
    # This connection also keeps the X server from resetting between workers.
    observer = Display()

    def held():
        """Whether any key, and any mouse button, are down on the test display."""
        keys = any(observer.query_keymap())
        buttons = X.Button1Mask | X.Button2Mask | X.Button3Mask
        return keys, bool(observer.screen().root.query_pointer().mask & buttons)

    async def pressed():
        """Wait until the running call holds a key and a button, however busy the host is."""
        for _ in range(100):
            if held() == (True, True):
                return
            await asyncio.sleep(0.05)
        raise AssertionError("The call never pressed its key and button.")

    # A patterned background, so a screenshot taken at the wrong place differs.
    subprocess.run(["xsetroot", "-mod", "16", "16"], check=True)

    for name in ("server.py", "worker.py", "owndesk-mcp"):
        (tmp / "mcp").mkdir(exist_ok=True)
        shutil.copy(ROOT / "mcp" / name, tmp / "mcp" / name)
    server = tmp / "mcp/server.py"
    cli = tmp / "bin/agent-desktop"
    cli.parent.mkdir()
    # Match the allocator's device and inode identity, even on the test X server.
    cli.write_text("""#!/bin/bash
echo "$1" >> "$HOME/requests"
lease=$(stat -c '%d:%i' "$HOME/lease") || exit 1
case $1 in
    _env) [[ ! -e $HOME/slow-env ]] || sleep 6; unset WAYLAND_DISPLAY; export XDG_SESSION_TYPE=x11 AGENT_DESKTOP_LEASE_ID=$lease XDG_RUNTIME_DIR="$HOME/xdg" DBUS_SESSION_BUS_ADDRESS=unix:path=/unused XDG_CONFIG_HOME="$HOME/config"; env -0 ;;
    _guard)
        [[ $AGENT_DESKTOP_EXPECTED_LEASE == "$lease" ]] || { echo 'The private desktop lease or display changed.' >&2; exit 4; }
        [[ ! -e $HOME/paused ]] || { echo 'Human takeover requires explicit release.' >&2; exit 3; }
        if [[ $# == 2 ]]; then [[ $2 == "$PPID" ]] || exit 1; echo "$2" >> "$HOME/joined"; fi ;;
    _launch) pwd > "$HOME/launch-cwd"; exit 1 ;;
    *) exit 2 ;;
esac
""")
    cli.chmod(0o700)
    client_lock = tmp / ".local/state/agent-desktop" / sha256(b"protocol-test").hexdigest()[:12] / "client.lock"

    def lock_free():
        with open(client_lock, "rb") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return False
            return True

    lease = tmp / "lease"
    lease.touch()

    def restart():
        old = lease.stat()
        replacement = tmp / "next-lease"
        replacement.touch()
        replacement.replace(lease)
        return f"{old.st_dev}:{old.st_ino}"

    async with client(server, "protocol-test", HOME=str(tmp)) as session:
        tools = (await session.list_tools()).tools
        assert [tool.name for tool in tools] == ["python"] and len(tools[0].description.encode()) < 1200
        assert not (tmp / "requests").exists() and not (tmp / ".local").exists()
        # Text comes before images, and the first attach has no restart notice.
        text, block = await call(session, "import os; value = 42; log('shown'); display(screenshot())")
        assert text.text == "shown\n" and text.type == "text"
        png(block)
        for helper in ("windows()", "ui()", "screenshot()", "view(0)", "drag(10, 10, 20, 20)",
                       "pyautogui.pixel(1, 1)", "paste_text('test')"):
            block, = await call(session, "os.environ['XAUTHORITY'] = '/unassigned'\n" + helper, error=True)
            assert "private desktop display is unavailable" in block.text
        # Screenshots come straight from X, so none passes through a file in the working directory.
        saved = tmp / "region.png"
        block, = await call(session, "path = os.environ['PATH']; os.environ['PATH'] = ''  # no scrot to fall back on\n"
                            f"try: size = pyautogui.screenshot({str(saved)!r}, region=(5, 5, 10, 20)).size; "
                            "pixel = pyautogui.pixel(1, 1)\n"
                            "finally: os.environ['PATH'] = path\n"
                            "log(size, len(pixel))")
        assert block.text == "(10, 20) 3\n" and Image.open(saved).size == (10, 20), block.text
        block, = await call(session, "full, part = pyautogui.screenshot(), pyautogui.screenshot(region=(5, 3, 10, 20))\n"
                            "log(part.tobytes() == full.crop((5, 3, 15, 23)).tobytes(), "
                            "part.tobytes() != full.crop((0, 0, 10, 20)).tobytes())")
        assert block.text == "True True\n", block.text  # The region is taken where it was asked for.
        # Keep an immutable comparison frame even if the caller edits its PIL image.
        shown, = await call(session, "copy = view(0); copy.paste('red', (0,0,1,1))")
        original = png(shown)
        duration, same = await call(session, "t=time.monotonic(); view(0, change_timeout=.25); log(time.monotonic()-t)")
        assert float(duration.text) >= .25 and png(same).tobytes() == original.tobytes()
        root = observer.screen().root
        ink = root.create_gc(foreground=0xff0000)
        root.fill_rectangle(ink, 55, 44, 1, 1)
        observer.sync()
        duration, changed = await call(session, "t=time.monotonic(); view(0, change_timeout=3); log(time.monotonic()-t)")
        assert float(duration.text) < 2.5 and png(changed).getpixel((55, 44)) == (255, 0, 0)
        # Xlib decodes valid UTF-8 data (here c3 a9 11 00), but other colors stay bytes.
        root.fill_rectangle(root.create_gc(foreground=0x11a9c3), 76, 61, 1, 1)
        root.fill_rectangle(root.create_gc(foreground=0x1e8f73), 1279, 799, 1, 1)
        observer.sync()
        block, = await call(session, """import pyscreeze
img = screenshot()
for x, y, w, h in ((76, 61, 1, 1), (20, 20, 256, 128), (-2, -2, 13, 17), (1279, 799, 3, 5)):
    assert screenshot(region=(x, y, w, h)).tobytes() == img.crop((x, y, x+w, y+h)).tobytes()
for pt in ((55, 44), (76, 61), (55.9, 44.2), (-1, -1), (-1280, -800), (16, 35)):
    rgb = pyautogui.pixel(*pt)
    assert isinstance(rgb, pyscreeze.RGB) and rgb == img.getpixel(pt), (pt, rgb)
assert pyautogui.pixelMatchesColor(55, 44, (255, 0, 0))
assert pyautogui.pixelMatchesColor(-1, -1, (30, 143, 116), tolerance=1)
for x, y in ((-1281, 0), (0, -801), (1280, 0), (0, 800)):
    try: pyautogui.pixel(x, y)
    except IndexError: continue
    raise AssertionError('out of bounds')
log('sampled')""")
        assert block.text == "sampled\n"
        assert not lock_free()
        with open(client_lock, "rb") as probe:      # Shared, so the thread's next session can connect.
            fcntl.flock(probe, fcntl.LOCK_SH | fcntl.LOCK_NB)
        entered, leave = tmp / "entered", tmp / "leave"
        busy = asyncio.create_task(call(session, f"open({str(entered)!r}, 'w').close()\n"
                                                 f"while not os.path.exists({str(leave)!r}): time.sleep(0.02)"))
        while not entered.exists():                 # The call is running for as long as the probe needs.
            await asyncio.sleep(0.02)
        with open(client_lock.with_name("batch.lock"), "rb") as probe:
            try:
                fcntl.flock(probe, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                pass                                # Exclusive, so nothing else drives the desktop mid-call.
            else:
                raise AssertionError("The batch lock is not exclusive.")
        leave.touch()
        await busy
        block, = await call(session, "paste_text('x')", error=True)  # The stub tree has no paste helper.
        assert "Traceback" in block.text, block.text
        block, = await call(session, "log(subprocess.run(['true']).returncode)")  # The guide uses it unimported.
        assert block.text == "0\n", block.text
        block, = await call(session, "log((value, windows(), ui()))")
        assert block.text.strip() == "(42, 'No app windows.', 'No matching app window.')"
        block, = await call(session, "log(os.getpid())")
        pid = int(block.text)
        assert (tmp / "joined").read_text().split() == [str(pid)]
        os.utime(lease, (1, 1))
        await call(session, "launch('missing')", error=True)
        assert (tmp / "launch-cwd").read_text().strip() == str(tmp)
        assert lease.stat().st_mtime > 1

        # A pending takeover blocks the batch but keeps the worker and its variables.
        (tmp / "paused").touch()
        block, = await call(session, "raise AssertionError('must not execute')", error=True)
        assert block.text == "Human takeover requires explicit release.", block.text
        assert (tmp / "requests").read_text().splitlines()[-1] == "_guard"
        (tmp / "paused").unlink()
        block, = await call(session, "log(value, os.getpid())")
        assert block.text.split() == ["42", str(pid)]

        # The worker dies with its desktop, which restarts with a new lease.
        os.kill(pid, signal.SIGKILL)
        # systemd can stop the desktop while the MCP client stays idle.
        # The front is the worker's parent and must reap it before the next request.
        for _ in range(100):
            if gone(pid):
                break
            await asyncio.sleep(.01)
        assert gone(pid), "dead worker retained until the next call"
        restart()
        block, = await call(session, "log('value' in globals())")
        assert block.text == f"{RESTARTED}\nFalse\n", block.text
        block, = await call(session, "import os; value = 7; log(os.getpid())")
        assert int(block.text) != pid
        pid = int(block.text)

        # A lease change seen by the guard also reattaches once before running.
        old = restart()
        block, = await call(session, "log('value' in globals())")
        assert block.text == f"{RESTARTED}\nFalse\n", block.text
        assert gone(pid)

        # A delayed cleanup can still connect when a display number is reused.
        await call(session, "pyautogui.keyDown('shift'); pyautogui.mouseDown()")
        assert held() == (True, True)
        env = dict(os.environ, XDG_RUNTIME_DIR=str(tmp / "xdg"), AGENT_DESKTOP_LEASE_ID=old)
        subprocess.run([sys.executable, "-B", tmp / "mcp/worker.py", "release"],
                       input=b"{}", env=env, timeout=5, check=True)
        assert held() == (True, True), "stale cleanup changed new desktop input"
        await call(session, "pyautogui.mouseUp(); pyautogui.keyUp('shift')")
        assert held() == (False, False)
        await call(session, "drag(680, 100, 250, 400)")
        pointer = observer.screen().root.query_pointer()
        assert (pointer.root_x, pointer.root_y) == (250, 400) and held() == (False, False)

        # Worker death between two batches must not shift the next input
        # or leave a button held on the live desktop.
        block, = await call(session, "import os; value = 8; log(os.getpid())")
        await call(session, "pyautogui.keyDown('shift'); pyautogui.mouseDown()")
        assert held() == (True, True)
        pid = int(block.text)
        os.kill(pid, signal.SIGKILL)
        block, = await call(session, "log('value' in globals())")
        assert block.text == "The Python worker stopped. Python variables were reset.\nFalse\n", block.text
        assert held() == (False, False), "interrupted gesture survived worker death"

        # Even a worker that last held input must not send releases
        # while a different batch owns the display.
        await call(session, "pyautogui.keyDown('shift'); pyautogui.mouseDown()")
        assert held() == (True, True)
        block, = await call(session, "import os; log(os.getpid())")
        pid = int(block.text)
        with open(client_lock.with_name("batch.lock"), "rb") as other, viewer_input(observer) as active:
            fcntl.flock(other, fcntl.LOCK_EX)
            os.kill(pid, signal.SIGKILL)
            for _ in range(100):
                if gone(pid):
                    break
                await asyncio.sleep(.01)
            await session.send_ping()
            assert gone(pid) and active() == (True, True)
        block, = await call(session, "import os; log(os.getpid())")
        assert "variables were reset" in block.text
        block, = await call(session, "log(os.getpid())")
        pid = int(block.text)
    for _ in range(100):
        if gone(pid):
            break
        await asyncio.sleep(.02)
    assert gone(pid) and lock_free()

    # Disconnecting between two successful batches must not leave a
    # modifier or drag active on the desktop for the next connection.
    async with client(server, "protocol-test", HOME=str(tmp)) as session:
        await call(session, "pyautogui.keyDown('shift'); pyautogui.mouseDown()")
        assert held() == (True, True)
    assert lock_free() and held() == (False, False), "client disconnect left stuck input"

    # A second idle connection closing must not change a gesture that
    # started after its own last call, even when that call was text only.
    async with client(server, "protocol-test", HOME=str(tmp)) as active:
        async with client(server, "protocol-test", HOME=str(tmp)) as spare:
            await call(spare, "log(1)")
            await call(active, "pyautogui.keyDown('shift'); pyautogui.mouseDown()")
        assert held() == (True, True), "idle client released another worker's gesture"
        async with client(server, "protocol-test", HOME=str(tmp)) as spare:
            await call(spare, "log(windows())")
        assert held() == (True, True), "a read was mistaken for a key-down"
        async with client(server, "protocol-test", HOME=str(tmp)) as spare:
            await call(spare, "raise ValueError('read failed')", error=True)
        assert held() == (True, True), "read error interrupted another worker's gesture"
        async with client(server, "protocol-test", HOME=str(tmp)) as spare:
            await call(spare, "import os; os._exit(3)", error=True)
        assert held() == (True, True), "failed reader released another worker's gesture"
        original = observer.query_keymap(), observer.screen().root.query_pointer().mask
        async with client(server, "protocol-test", HOME=str(tmp)) as spare:
            await call(spare, "pyautogui.keyDown('ctrl'); pyautogui.mouseDown(button='right')")
            assert observer.screen().root.query_pointer().mask & X.Button3Mask
        assert original == (observer.query_keymap(), observer.screen().root.query_pointer().mask), (
            "wrong gesture after second client exit")
        await call(active, "pyautogui.mouseUp(); pyautogui.keyUp('shift')")
    assert held() == (False, False)

    # A second client is reading while the owner of a held gesture disconnects.
    async with client(server, "protocol-test", HOME=str(tmp)) as reader:
        await call(reader, "log(windows())")
        async with client(server, "protocol-test", HOME=str(tmp)) as active:
            await call(active, "pyautogui.keyDown('shift'); pyautogui.mouseDown()")
            mark, resume = tmp / "busy-reader", tmp / "resume-reader"
            pending = asyncio.create_task(call(reader, f"""import os
open({str(mark)!r}, 'w').close()
while not os.path.exists({str(resume)!r}): time.sleep(.02)
log(windows())"""))
            async with asyncio.timeout(3):
                while not mark.exists():
                    await asyncio.sleep(.01)
        during = held()
        resume.touch()
        await pending
        assert during == (True, True), "released input inside another batch"
        for _ in range(100):
            if held() == (False, False):
                break
            await asyncio.sleep(.01)
        assert held() == (False, False), "orphaned gesture after overlapping read"

    # A viewer can take control after the final worker reply. Even with an
    # earlier interrupted gesture, disconnect must recheck the current guard.
    async with client(server, "protocol-test", HOME=str(tmp)) as session:
        await call(session, "pyautogui.keyDown('shift'); pyautogui.mouseDown()")
        (tmp / "paused").touch()
    assert held() == (True, True), "client disconnect released viewer input"
    (tmp / "paused").unlink()
    async with client(server, "protocol-test", HOME=str(tmp)) as session:
        block, = await call(session, """from Xlib import X, display as xd
observer = xd.Display()
log(any(observer.query_keymap()), bool(observer.screen().root.query_pointer().mask & X.Button1Mask))
observer.close()""")
        assert block.text == "False False\n", "first batch inherited a disconnected drag"
    assert held() == (False, False)

    # First use can come from a function, an explicit import or an attribute assignment.
    async with client(server, "protocol-test", HOME=str(tmp)) as session:
        block, = await call(session, """import sys
log(windows(), 'tkinter' in sys.modules, 'PIL.Image' in sys.modules)
def color():
    return pyautogui.pixel(13, 17)
""")
        assert block.text.strip() == "No app windows. False False"
        block, = await call(session, """import os
os.environ["XAUTHORITY"] = "/unassigned"
pyautogui.PAUSE = 0.0123
log(color())
""", error=True)
        assert "private desktop display is unavailable" in block.text
        block, = await call(session, """import pyautogui as input_module, pyscreeze
assert input_module is pyautogui and input_module.PAUSE == 0.0123
assert input_module.screenshot is screenshot is pyscreeze.screenshot
assert color() == screenshot().getpixel((13, 17)) == pyscreeze.pixel(13, 17)
log(windows())""")
        assert block.text == "No app windows.\n"

    # Simultaneous first reads must share one fully initialized module.
    async with client(server, "protocol-test", HOME=str(tmp)) as session:
        block, = await call(session, """from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
ready = Barrier(8)
def first_access(_):
    ready.wait(timeout=3)
    return pyautogui.size
with ThreadPoolExecutor(max_workers=8) as pool:
    readers = list(pool.map(first_access, range(8)))
assert all(read is pyautogui.size for read in readers)
from pyautogui import pixel, screenshot as shot
import pyscreeze
assert pixel is pyautogui.pixel is pyscreeze.pixel
assert shot is screenshot is pyscreeze.screenshot
log(pyautogui.size() == (1280,800))""")
        assert block.text == "True\n"

    # A call past the deadline kills the worker group and keeps the desktop.
    async with client(server, "protocol-test", HOME=str(tmp), OWNDESK_CALL_SECONDS="4") as session:
        block, = await call(session, "import os, subprocess; value = 1; pyautogui.keyDown('ctrl'); pyautogui.mouseDown(); "
                            "child = subprocess.Popen(['sleep', '60']); log(os.getpid(), child.pid)")
        pid, child = map(int, block.text.split())
        assert held() == (True, True)
        started = time.monotonic()
        block, = await call(session, "time.sleep(30)", error=True)
        assert time.monotonic() - started < 7
        assert block.text == ("The call ran longer than 4 s and was stopped. Python variables were reset. "
                              "The desktop and its apps are still running. Split long waits across calls."), block.text
        assert gone(pid)
        for _ in range(100):
            if gone(child):
                break
            await asyncio.sleep(.02)
        assert gone(child)
        assert held() == (False, False)  # The stopped call's key and button were released.
        block, = await call(session, "pyautogui.keyDown('shift'); pyautogui.mouseDown(button='right'); "
                            "pyautogui.mouseDown(button='middle'); raise ValueError('midway')", error=True)
        assert "ValueError: midway" in block.text and held() == (False, False)
        block, = await call(session, "log('value' in globals())")
        assert block.text == "False\n", block.text

        # Inject loss of PyAutoGUI's own X connection. Cleanup and text reads must still work.
        block, = await call(session, "pyautogui.keyDown('ctrl'); pyautogui.mouseDown(); "
                            "pyautogui.platformModule._display.close(); raise ValueError('closed')", error=True)
        assert "ValueError: closed" in block.text and held() == (False, False)
        block, = await call(session, "log(windows())")
        assert block.text == "No app windows.\n", block.text

    # The same deadline covers a desktop that is slow to start.
    (tmp / "slow-env").touch()
    async with client(server, "protocol-test", HOME=str(tmp), OWNDESK_CALL_SECONDS="2") as session:
        started = time.monotonic()
        block, = await call(session, "log(1)", error=True)
        assert time.monotonic() - started < 5
        assert block.text == "The desktop did not start within 2 s. Retry the call.", block.text
        (tmp / "slow-env").unlink()
        block, = await call(session, "log(1)")
        assert block.text == "1\n", block.text

    # A thread that already has desktop state holds its client lock before its first call.
    async with client(server, "protocol-test", HOME=str(tmp)) as session:
        await session.list_tools()
        assert not lock_free()
    await asyncio.sleep(0.3)
    assert lock_free()

    # A worker that dies after acting is reported, and its code is not run again.
    async with client(server, "protocol-test", HOME=str(tmp)) as session:
        acted = tmp / "acted"
        block, = await call(session, f"import os; open({str(acted)!r}, 'a').write('x'); os._exit(1)", error=True)
        assert block.text.startswith("The Python worker exited during the call."), block.text
        assert acted.read_text() == "x"
        block, = await call(session, "log(1)")
        assert block.text == "1\n", block.text

    # A cancelled call stops its code. The session keeps working with a new worker.
    async with client(server, "protocol-test", HOME=str(tmp)) as session:
        await call(session, "log(1)")
        marker, child = tmp / "cancelled", tmp / "cancelled-child"
        request = session._request_id
        pending = asyncio.create_task(call(
            session, f"import subprocess; subprocess.Popen(['sh', '-c', 'sleep 1.5; touch {child}']); "
                     f"pyautogui.keyDown('ctrl'); pyautogui.mouseDown(); time.sleep(1.5); "
                     f"open({str(marker)!r}, 'w').close()"))
        await pressed()
        await session.send_notification(ClientNotification(CancelledNotification(
            params=CancelledNotificationParams(requestId=request, reason="test"))))
        try:
            await pending
        except McpError:
            pass
        else:
            raise AssertionError("The cancelled call returned a result.")
        await asyncio.sleep(1.5)
        assert not marker.exists() and not child.exists() and held() == (False, False)
        block, = await call(session, "log(2)")
        assert block.text == "The Python worker stopped. Python variables were reset.\n2\n", block.text

        # A call cancelled while it waits behind another never runs, and the other keeps its worker.
        queued = tmp / "queued"
        first = asyncio.create_task(call(session, "kept = 7; time.sleep(1.5); log('first')"))
        await asyncio.sleep(0.3)
        request = session._request_id
        pending = asyncio.create_task(call(session, f"open({str(queued)!r}, 'w').close()"))
        await asyncio.sleep(0.3)
        await session.send_notification(ClientNotification(CancelledNotification(
            params=CancelledNotificationParams(requestId=request, reason="test"))))
        try:
            await pending
        except McpError:
            pass
        else:
            raise AssertionError("The cancelled queued call returned a result.")
        block, = await first
        assert block.text == "first\n", block.text
        block, = await call(session, "log(kept)")
        assert block.text == "7\n" and not queued.exists(), block.text

    # A queued call shares its deadline with the time it spent waiting.
    async with client(server, "protocol-test", HOME=str(tmp), OWNDESK_CALL_SECONDS="3") as session:
        await call(session, "log(1)")
        first = asyncio.create_task(call(session, "time.sleep(2.5); log('first')"))
        await asyncio.sleep(0.2)
        started = time.monotonic()
        block, = await call(session, "time.sleep(1); log('second')", error=True)
        assert time.monotonic() - started < 5
        assert block.text.startswith("The call ran longer than 3 s and was stopped."), block.text
        block, = await first
        assert block.text == "first\n", block.text

    async def blocked_write(pid, session, marker, data):
        os.kill(pid, signal.SIGSTOP)
        pending = asyncio.create_task(call(session,
            f"open({str(marker)!r}, 'a').write('late')\n# {data}", error=True))
        try:
            await asyncio.sleep(.25)
            await asyncio.wait_for(session.send_ping(), 1)
            block, = await asyncio.wait_for(pending, 3)
        except TimeoutError as e:
            raise AssertionError("A full worker pipe blocked MCP beyond its deadline") from e
        finally:
            if not gone(pid):
                os.kill(pid, signal.SIGKILL)
        assert block.text.startswith("The call ran longer than 2 s and was stopped.")
        assert gone(pid) and not marker.exists()

    # Writes to a stopped worker can exceed the pipe's capacity. The call
    # deadline still applies, before the worker can acknowledge or act.
    async with client(server, "protocol-test", HOME=str(tmp), OWNDESK_CALL_SECONDS="2") as session:
        marker = tmp / "late-input"
        block, = await call(session, "import os; log(os.getpid())")
        pid = int(block.text)
        data = "東" * 175000
        (tmp / "paused").touch()
        with viewer_input(observer) as still_held:
            await blocked_write(pid, session, marker, data)
            assert still_held() == (True, True), "agent timeout released viewer input"
        (tmp / "paused").unlink()
        block, = await call(session, f"value = {data!r}; log(len(value), value[-1])")
        assert block.text == f"{len(data)} 東\n" and not marker.exists()

    # SIGTERM to the front takes the running code down with it.
    marker, child = tmp / "terminated", tmp / "terminated-child"
    front = down = signalled = None
    try:
        async with client(server, "protocol-test", HOME=str(tmp)) as session:
            block, = await call(session, "import os; log(os.getppid())")
            front = int(block.text)
            pending = asyncio.create_task(call(
                session, f"import subprocess; subprocess.Popen(['sh', '-c', 'sleep 1.5; touch {child}']); "
                         f"pyautogui.keyDown('ctrl'); pyautogui.mouseDown(); time.sleep(1.5); "
                         f"open({str(marker)!r}, 'w').close()"))
            await pressed()
            down = held()
            os.kill(front, signal.SIGTERM)
            signalled = True
            await asyncio.wait_for(pending, 3)
    except KeyboardInterrupt:
        raise
    except BaseException:
        pass  # The transport closes underneath the client.
    await asyncio.sleep(1.5)
    assert signalled and down == (True, True)
    assert gone(front) and not marker.exists() and not child.exists() and held() == (False, False)


def test_preferences(tmp):
    path = tmp / "synthetic" / "Default" / "Preferences"
    seed = [sys.executable, "-IB", ROOT / "lib/chrome-preferences.py", path, tmp / "Downloads/mine"]
    subprocess.run(seed, check=True)
    content = json.loads(path.read_text())
    assert content["browser"]["session_restore_infobar_times_shown"] == 3
    assert content["signin"] == dict(allowed=False, allowed_on_next_startup=False)
    assert content["download"]["default_directory"] == str(tmp / "Downloads/mine")
    # Settings from an older profile or the login desktop are replaced.
    older = dict(content, download=dict(default_directory=str(tmp), prompt_for_download=True),
                 savefile=dict(default_directory=str(tmp)))
    path.write_text(json.dumps(older))
    subprocess.run(seed, check=True)
    assert json.loads(path.read_text()) == content
    content["custom"] = {"desktop": "独立"}
    content["browser"]["session_restore_infobar_times_shown"] = 7
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2))
    before = path.stat()
    subprocess.run(seed, check=True)
    assert os.path.samestat(before, path.stat()) and before.st_mtime_ns == path.stat().st_mtime_ns
    updated = dict(content, credentials_enable_service=True, sync={"requested": 0})
    path.write_text(json.dumps(updated))
    subprocess.run(seed, check=True)
    result = json.loads(path.read_text())
    assert result == content and result["sync"]["requested"] is False


def test_chrome_deadline():
    sys.path.insert(0, str(ROOT / "mcp"))
    import worker as server

    process = ("42", 1, True)
    with (patch.object(server, "time") as clock,
          patch.object(server, "chrome_process", return_value=process),
          patch.object(server, "read_chrome_endpoint") as endpoint):
        clock.monotonic.side_effect = [0, 9]
        endpoint.side_effect = [None, "ws://ready"]
        assert server.chrome_endpoint() == "ws://ready"

        with (patch.object(server, "chrome_process", side_effect=[None, process, process]),
              patch.object(server, "launch") as launch):
            clock.monotonic.side_effect = [0, .1, .6]
            endpoint.side_effect = ["ws://new"]
            assert server.chrome_endpoint() == "ws://new"
            launch.assert_called_once_with("chrome", "about:blank", wait=0)

        endpoint.reset_mock()
        clock.monotonic.side_effect = [0, 44, 45]
        endpoint.side_effect = [None, None]
        try:
            server.chrome_endpoint()
        except server.DesktopChromeError as error:
            assert "within 45 s. Retry browser()." in str(error)
        else:
            raise AssertionError("Missing Chrome endpoint should time out")
        assert endpoint.call_count == 2


async def test_fragmented_replies(tmp):
    # Exercise the compiled reader through real pipes, including coalesced
    # records, a truncated acknowledgment, and a split multibyte character.
    worker = tmp / "mcp/worker.py"
    worker.write_text(r'''
import json, sys, os, time
if sys.argv[1:] == ["preload"]:
    size = int.from_bytes(sys.stdin.buffer.read(8), "big")
    assert b"AGENT_DESKTOP_LEASE_ID=" in sys.stdin.buffer.read(size)
elif sys.argv[1:]:
    sys.exit(0)
for cmd in sys.stdin:
    code = json.loads(cmd)["code"]
    ack = b'{"started":true}\n'
    msg = dict(text="l'été\n東京", images=["a"*1100000], error=False)
    frame = json.dumps(msg,ensure_ascii=False).encode()+b"\n"
    if code == "coalesced":
        os.write(1, ack+frame)
    elif code == "split":
        for part in (ack[:3],ack[3:]+frame[:17],frame[17:-1],b"\n"):
            os.write(1,part)
            time.sleep(.01)
    elif code == "lost-ack":
        os.write(1,ack[:-1])
        sys.exit(1)
    elif code == "lost-frame":
        os.write(1,ack+frame[:-1])
        sys.exit(1)
    elif code == "stale":
        os.write(1,b'{"stale":true}\n')
        sys.exit(1)
''')
    async with client(tmp/"mcp/server.py", "protocol-test", HOME=str(tmp)) as session:
        for code in ("coalesced","split","coalesced"):
            block, img = await call(session, code)
            assert block.text == "l'été\n東京" and img.data=="a"*1100000
        for code in ("lost-ack", "stale","lost-frame"):
            block, = await call(session,code,error=True)
            assert ("exited during" if code=="lost-frame" else "changed again") in block.text


def test_reply_lifetime():
    # Send two requests through the real stdin/stdout loop in an isolated
    # process. Use a weak reference so the observer cannot retain the image.
    code = """
import sys, weakref
sys.path.insert(0, sys.argv[1])
import worker
class Reply(dict):
    pass
def scripted(code, send):
    global previous
    if code == 'observe':
        return {'held': previous() is not None}
    reply = Reply(text='a', error=False, images=[b'image',b'1234'])
    previous = weakref.ref(reply)
    return reply
worker.run_batch = scripted
worker.main()
"""
    output = subprocess.check_output([sys.executable, "-IB", "-c", code, ROOT / "mcp"],
                                     input=b'{"code":"image"}\n{"code":"observe"}\n', timeout=5)
    image, observation = map(json.loads, output.splitlines())
    assert image == {"text": "a", "error": False, "images": ["aW1hZ2U=", "MTIzNA=="]} and observation == {"held": False}, "retained worker reply"


def test_driver_options():
    import worker

    with patch.dict(os.environ), patch("playwright.sync_api.sync_playwright") as factory:
        keys = ("NODE_OPTIONS", "MALLOC_ARENA_MAX")
        for name in keys:
            os.environ.pop(name, None)
        def options():
            return tuple(os.environ.get(name) for name in keys)
        factory.return_value.start.side_effect = options
        assert worker.start_playwright() == ("--max-semi-space-size=2", "1")
        assert options() == (None, None)
        factory.return_value.start.side_effect = RuntimeError("failed to launch")
        try:
            worker.start_playwright()
        except RuntimeError:
            assert options() == (None, None)
        else:
            raise AssertionError("failed driver start hidden")
        factory.return_value.start.side_effect = options
        for configured in ("", "--max-semi-space-size=8"):
            os.environ["NODE_OPTIONS"] = configured
            assert worker.start_playwright() == (configured, "1") and options() == (configured, None)
        os.environ["MALLOC_ARENA_MAX"] = "4"
        assert worker.start_playwright() == options() == ("--max-semi-space-size=8", "4")


def test_output_cap():
    import worker

    text = worker.run_code("import sys; sys.stdout.write('h' * 30_000 + 'm' * 60_000 + 't' * 10_000)")["text"]
    assert text == "h" * 30_000 + "\n[60000 characters omitted]\n" + "t" * 10_000, len(text)
    # A page dump can contain non-BMP characters, invalid bytes and CRLF
    # across decoder boundaries. Limit the worker's peak, even on one long line.
    import tracemalloc
    chunk = "東" * 8191 + "🌎\r\n�"
    code = """import sys
for _ in range(256):
    sys.stdout.buffer.write(('東'*8191+'🌎\\r\\n').encode() + b'\\xff')
"""
    tracemalloc.start()
    try:
        response = worker.run_code(code)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    sample = chunk * 4
    expected = sample[:30000] + f"\n[{256*len(chunk)-40000} characters omitted]\n" + sample[-10000:]
    assert not response["error"] and response["text"] == expected
    assert peak < 2 << 20, f"capturing a bounded reply used {peak} bytes"

    from server import call_seconds
    assert call_seconds({}) == 100
    assert call_seconds({"OWNDESK_CALL_SECONDS": "12.5"}) == 12.5


def test_launch_wait():
    import worker as server

    with (patch.object(server, "desktop_command") as command,
          patch.object(server.subprocess, "run") as extra,
          patch.object(server, "window_lines") as read):
        command.return_value = subprocess.CompletedProcess([], 0, b"0x3")
        read.side_effect = [{1: "old"}, {2: "reminder", 3: "editor [focused]"}]
        assert server.launch("editor") == "editor [focused]"
        assert command.call_args.args == ("_launch", "--wait", "15.0", "0x00000001", "editor")
        command.return_value = subprocess.CompletedProcess([], 124)
        read.side_effect = None
        read.return_value = {1: "old"}
        assert server.launch("app", wait=.01) == "old\nNo new app window appeared within 0.01 seconds."
        read.reset_mock()
        command.return_value = subprocess.CompletedProcess([], 0, b"42")
        assert server.launch("app", wait=0) is None
        assert command.call_args.args == ("_launch", "app")
        read.assert_not_called()
        extra.assert_not_called()


def test_window_match():
    sys.path.insert(0, str(ROOT / "lib"))
    import apps

    # The MCP virtual environment lacks Gio. The desktop-entry fallback
    # must still recognize the class used by a running Chrome instance.
    assert "google-chrome" in apps.app_classes("chrome")

    # A Tk window has no advertised PID. One closed window or splash
    # must not hide it, and ignored windows should not be queried.
    clients = b"_NET_CLIENT_LIST(WINDOW): window id # 0x1, 0x2, 0x3, 0x4"
    tk = '_NET_WM_PID:  not found.\nWM_CLASS = "tk", "Tk"\n_NET_WM_NAME = "Test note"'
    with patch.object(apps.subprocess, "check_output", side_effect=[
            clients, subprocess.CalledProcessError(1, "xprop"),
            "_NET_WM_WINDOW_TYPE = _NET_WM_WINDOW_TYPE_SPLASH", tk]):
        assert apps.app_windows({"0x00000001"}) == [apps.Window("0x00000004", "0", "tk.Tk", "Test note")]

    # The editor forks a child in a separate session. A reminder from an
    # unrelated process even reports the same class before the editor maps.
    with subprocess.Popen(
        [sys.executable, "-c", "import subprocess; p=subprocess.Popen(['sleep','10'], "
         "start_new_session=True); print(p.pid, flush=True); p.wait()"],
        stdout=subprocess.PIPE, start_new_session=True,
    ) as editor:
        child = int(editor.stdout.readline())
        try:
            reminder = apps.Window("0x1", str(os.getpid()), "editor.Editor", "Reminder")
            requested = apps.Window("0x2", "0", "custom.Editor", "Editor")
            mapped = subprocess.CompletedProcess([], 0, b"Map State: IsViewable")
            with (patch.object(apps, "app_classes", return_value={"editor"}) as classes,
                  patch.object(apps, "app_windows") as read,
                  patch.object(apps, "x_client_pid", return_value=child) as owner,
                  patch.object(apps.subprocess, "run", return_value=mapped) as inspect):
                read.side_effect = [[reminder], [reminder], [reminder, requested], [reminder, requested]]
                assert apps.wait_window("editor", editor.pid, set(), 2, new_only=True) == requested
                classes.assert_not_called()
                owner.assert_called_with(requested.xid)
                read.side_effect = None
                read.return_value = [requested]
                unmapped = subprocess.CompletedProcess([], 0, b"Map State: IsUnmapped")
                inspect.side_effect = [unmapped, mapped]
                with patch.object(apps, "launcher_exited", return_value=True):
                    assert apps.wait_window("editor", 99999999, {"0x1"}, 2, new_only=True) == requested
                classes.assert_called_once_with("editor")
                assert inspect.call_count == 3
        finally:
            os.kill(child, 15)


def test_launch(tmp):
    args = ["/usr/bin/python3", ROOT / "lib/apps.py"]
    activation = ["systemd-socket-activate", f"--listen={tmp}/apps.sock", "--setenv=DISPLAY", "--"]
    with subprocess.Popen([*activation, *args, "serve", tmp, tmp, "1280x800"]) as service:
        try:
            for _ in range(100):
                if (tmp / "apps.sock").is_socket():
                    break
                time.sleep(.02)
            assert not (tmp / "apps.ready").exists()
            # A launch acknowledgment must work without a readable display.
            env = dict(os.environ, DISPLAY="")
            def open_app(*command):
                return subprocess.run([*args, "open", tmp, "accept", *command], env=env, capture_output=True)
            accepted = open_app("/usr/bin/touch", tmp / "launched")
            assert accepted.returncode == 0 and int(accepted.stdout) > 1
            for _ in range(100):
                if (tmp / "launched").exists():
                    break
                time.sleep(.01)
            assert (tmp / "launched").exists() and (tmp / "apps.ready").is_file()
            assert Path(f"/proc/{service.pid}/exe").samefile("/usr/bin/python3")
            child = open_app("/bin/sh", "-c", 'test -z "$LISTEN_FDS" && test -n "$DISPLAY" && touch "$1"',
                             "test", tmp / "inherited")
            assert child.returncode == 0
            # A child that exits between requests is reaped even if the socket stays idle.
            delayed = open_app("/usr/bin/sleep", "0.15")
            assert delayed.returncode == 0
            children = [Path(f"/proc/{int(result.stdout)}") for result in (accepted, delayed)]
            for _ in range(150):
                if not any(p.exists() for p in children):
                    break
                time.sleep(.01)
            assert not any(p.exists() for p in children)
            assert (tmp / "inherited").is_file()
            assert open_app("/missing/owndesk-app").returncode != 0
            assert b"unavailable" in open_app("missing-owndesk.desktop").stderr
        finally:
            service.terminate()


def test_popup_coordinates():
    import worker as server
    from Xlib import X, Xatom
    from Xlib.display import Display

    with closing(Display()) as connection:
        root = connection.screen().root
        target = root.create_window(0, 0, 100, 100, 0, X.CopyFromParent)
        target.map()
        root.change_property(connection.intern_atom("_NET_ACTIVE_WINDOW"), Xatom.WINDOW, 32, [target.id])
        # The popup overlaps the target and extends past its right edge.
        popup = root.create_window(50, 0, 100, 100, 0, X.CopyFromParent, override_redirect=True)
        popup.map()
        pid = connection.intern_atom("_NET_WM_PID")
        tree = [("target", (10, 20), (0, 0)), ("button", (60, 20), (0, 0)),
                ("menu", (60, 20), (50, 0)), ("submenu", (140, 20), (50, 0))]
        covered = "target (10, 20)\nbutton -\nmenu (60, 20)\nsubmenu (140, 20)"

        def filtered():
            return server.filter_ui_coordinates(connection, root, target, 10, (0, 0, 100, 100), True, tree)

        popup.change_property(pid, Xatom.CARDINAL, 32, [11])
        assert filtered().endswith("target (10, 20)\nbutton -\nmenu -\nsubmenu -")
        popup.change_property(pid, Xatom.CARDINAL, 32, [10])
        assert filtered().endswith(covered)
        popup.unmap()
        assert filtered().endswith("target (10, 20)\nbutton (60, 20)\nmenu -\nsubmenu -")
        popup.map()
        popup.delete_property(pid)
        popup.change_property(Xatom.WM_TRANSIENT_FOR, Xatom.WINDOW, 32, [target.id])
        assert filtered().endswith(covered)
        popup.change_attributes(override_redirect=False)
        frame = root.create_window(48, 0, 105, 102, 0, X.CopyFromParent)
        frame.map()
        popup.reparent(frame, 2, 0)
        popup.map()
        assert filtered().endswith(covered)
        popup.delete_property(Xatom.WM_TRANSIENT_FOR)
        assert filtered().endswith("target (10, 20)\nbutton -\nmenu -\nsubmenu -")

        tree = [("visible", (15, 10), (-5, -24)), ("covered", (60, 10), (-5, -24)),
                ("unknown", (15, 10), (0, -24)), ("clipped", (15, 80), (-5, -24))]
        target.change_property(connection.intern_atom("_NET_FRAME_EXTENTS"), Xatom.CARDINAL,
                               32, [5, 5, 24, 5])
        assert filtered().endswith("visible -\ncovered -\nunknown -\nclipped -")
        target.set_wm_class("libreoffice", "libreoffice-calc")
        assert filtered().endswith("visible (20, 34)\ncovered -\nunknown -\nclipped -")


def test_prune(tmp, manager):
    from prune import prune
    root = tmp / ".local/share/agent-desktop"
    tokens = [f"{n:012x}" for n in range(10)]
    for token in tokens:
        profile = root / token
        profile.mkdir(parents=True)
        (profile / "nested").touch()
        for file in (profile / "nested", profile):
            os.utime(file, (1, 1))
    (root / tokens[1] / "nested").touch()
    # Recent profiles with Chrome caches: stopped, running, leased and just stopped.
    caches = ("chrome/Default/Cache", "chrome/Default/Code Cache", "chrome/component_crx_cache")
    hour_ago = time.time() - 3600
    for token in (tokens[1], *tokens[7:]):
        for cache in caches:
            (root / token / cache / "data").mkdir(parents=True)
        for name in ("Cookies", "Preferences"):
            (root / token / "chrome/Default" / name).touch()
        if token != tokens[9]:
            os.utime(root / token, (hour_ago, hour_ago))
    # Only caches inside Chrome's own profile directories are cleared, and links are not followed.
    kept = ("chrome/CustomData/Cache", "chrome/Linked/Cache")
    (root / tokens[1] / kept[0]).mkdir(parents=True)
    (tmp / "elsewhere/Cache").mkdir(parents=True)
    (tmp / "elsewhere/Preferences").touch()
    (root / tokens[1] / "chrome/Linked").symlink_to(tmp / "elsewhere", target_is_directory=True)
    os.utime(root / tokens[1], (hour_ago, hour_ago))
    for token in (tokens[2], tokens[8]):
        runtime = tmp / f"agent-desktop-{token}"
        runtime.mkdir()
        (runtime / "lease").touch()
    (root / tokens[4]).touch()
    (root / "ffffffffffff").symlink_to(root / tokens[1])
    (root / "other").mkdir()
    active = {f"agent-desktop@{tokens[i]}.service" for i in (3, 7)}

    def units(states, names, timeout):
        name, = names
        return [(name, "", "loaded", "active", "", "", "", 0, "", "")] if name in active else []

    manager.ListUnitsByPatterns.side_effect = units
    prune(root, tmp, 7, True)
    assert all((root / t).is_dir() for t in tokens)
    assert all((root / tokens[1] / cache).is_dir() for cache in caches)
    alias = tmp / "profile root"
    alias.symlink_to(root, target_is_directory=True)
    mountinfo = f"1 0 0:1 / {root / tokens[6] / 'nested'} rw - tmpfs tmpfs rw"
    with patch.object(Path, "read_text", return_value=mountinfo):
        prune(alias, tmp, 7, False)
    assert {p.name for p in root.iterdir()} == {*tokens[1:5], *tokens[6:], "ffffffffffff", "other"}
    # A stopped profile loses its caches and keeps its sign-ins.
    assert not any((root / tokens[1] / cache).exists() for cache in caches)
    assert (root / tokens[1] / "chrome/Default/Cookies").exists()
    assert all((root / tokens[1] / name).is_dir() for name in kept)
    assert all((root / token / cache).is_dir() for token in tokens[7:] for cache in caches)

    # A profile whose caches cannot be moved is reported and does not stop the sweep.
    os.utime(root / tokens[9], (hour_ago, hour_ago))
    active.clear()
    (root / tokens[7] / "chrome/Default").chmod(0o555)
    try:
        prune(root, tmp, 7, False)
    except SystemExit as stop:
        assert "1 profile" in str(stop.code)
    else:
        raise AssertionError("prune hid a failure")
    finally:
        (root / tokens[7] / "chrome/Default").chmod(0o755)
    assert (root / tokens[7] / "chrome/Default/Cache").is_dir()
    assert not (root / tokens[9] / "chrome/Default/Cache").exists()
    with (tmp / "agent-desktop-prune.lock").open("a") as other:
        fcntl.flock(other, fcntl.LOCK_EX)
        (root / ".prune-busy").mkdir()
        prune(root, tmp, 7, False)
        assert (root / ".prune-busy").is_dir()
    (root / ".prune-busy").rmdir()

    # A detached tree that failed to delete is retried by the next run.
    stuck = root / ".prune-stuck" / "cache"
    stuck.mkdir(parents=True)
    (stuck / "old").touch()
    stuck.chmod(0o555)
    prune(root, tmp, 7, False)
    assert (stuck / "old").exists()
    stuck.chmod(0o755)
    prune(root, tmp, 7, False)
    assert not (root / ".prune-stuck").exists()


if __name__ == "__main__":
    with TemporaryDirectory() as work:
        asyncio.run(protocol(Path(work)))
        test_preferences(Path(work))
        test_chrome_deadline()
        asyncio.run(test_fragmented_replies(Path(work)))
        test_reply_lifetime()
        test_driver_options()
        test_output_cap()
        test_launch_wait()
        test_window_match()
        test_launch(Path(work))
        test_popup_coordinates()
        sys.path.insert(0, str(ROOT / "lib"))
        with patch("pool.user_manager") as manager:
            test_prune(Path(work), manager.return_value)
    print("PASS protocol discovery, PNG, worker deadline, restarts, takeover, native text reads, persistence, launch errors, output cap, CLI arguments and retention")
