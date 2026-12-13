"""Interleave real commands on disposable services. Signal only a validated member via its pidfd."""
import asyncio
from contextlib import closing, contextmanager, suppress
import fcntl
import json
import os
from pathlib import Path
from unittest.mock import patch
import re
import signal
import socket
import subprocess

from isolation import COLORS, PROBE, open_probe
from lab import HOME, group_of, is_active, require, run_lab, runtime, until
from runtime import DATA, STATE, argv, ctl, pids, properties, token, unit, verify_desktop, worker_pid
from protocol import viewer_input
from Xlib.display import Display


def member(group, command):
    for pid in pids(group):
        try:
            if command in argv(pid):
                return pid
        except (FileNotFoundError, ProcessLookupError):
            continue


def state(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except FileNotFoundError:
        return None


@contextmanager
def paused(pid, group, command):
    fd = os.pidfd_open(pid)
    try:
        require(pid in pids(group) and command in argv(pid), "unexpected process")
        signal.pidfd_send_signal(fd, signal.SIGSTOP)
        try:
            yield
        finally:
            with suppress(ProcessLookupError):
                signal.pidfd_send_signal(fd, signal.SIGCONT)
    finally:
        os.close(fd)


async def focus(lab):
    t = lab.new("focus")
    a, b = HOME / f"{t}-a.txt", HOME / f"{t}-b.txt"
    async with lab.connect(t) as session:
        await open_probe(lab, session, a, COLORS[0])
        owner = int(await lab.ask(session, """owner = subprocess.Popen(['xclip','-quiet','-selection','clipboard'],
    stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
owner.stdin.write(b'synthetic')
owner.stdin.close()
time.sleep(.1)
assert subprocess.check_output(['xclip','-o','-selection','clipboard']) == b'synthetic'
log(owner.pid)"""))
        group = lab.observe(t)
        with paused(owner, group, "xclip"):
            await until(lambda: state(owner) == "T")
            pending = asyncio.create_task(session.call_tool("python", {"code": "paste_text('only-for-first')"}))
            await until(lambda: member(group, str(lab.release / "lib/text.py")))
            # Stall the previous clipboard while a different app becomes the foreground target.
            await asyncio.sleep(.25)
            require(not pending.done(), "paste did not wait for clipboard")
            lab.command(t, "open", "--wait", "/usr/bin/python3", PROBE, str(b), COLORS[1])
        reply = await asyncio.wait_for(pending, 15)
        require(b.stem in (await lab.ask(session, "log(windows())")).splitlines()[0], "focus did not change")
        lab.event("paste-interrupted", first=int(bool(a.read_text())), other=int(bool(b.read_text())),
                  rejected=int(bool(reply.isError)))
        require(reply.isError and not a.read_text() and not b.read_text(), "misdirected paste")
        await lab.ask(session, "paste_text('retry')")
        await until(lambda: b.read_text() == "retry")
        await lab.ask(session, "assert subprocess.check_output(['xclip','-o','-selection','clipboard']) == b'synthetic'")
    lab.stop(t)


async def delayed_paste(lab):
    # A browser can request CLIPBOARD before running the page's paste handlers
    # and check its sequence number again after the last callback returns.
    t = lab.new("delayed")
    async with lab.connect(t) as session:
        await lab.ask(session, """p = browser()
import json
clip = ['xclip', '-selection', 'clipboard']
subprocess.run(clip, input=b'previous', check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
limit = time.monotonic() + 2
while subprocess.run(clip+['-o'], capture_output=True).stdout != b'previous':
    if time.monotonic() >= limit:
        raise TimeoutError()
    time.sleep(.02)
p.set_content('<input><div contenteditable></div>')
p.bring_to_front()
p.evaluate('''() => {
  for (const type of ['keydown','paste','beforeinput','input']) {
    addEventListener(type, e => {
      if (!e.isTrusted || (type === 'keydown' && e.key !== 'v')) return
      counts[type]++
      if (stage === 'read' && type === 'paste') e.clipboardData.getData('text/plain')
      if (type === stage || (stage === 'read' && type === 'paste')) {
        const end = performance.now() + 600
        while (performance.now() < end) {}
      }
    }, true)
  }
}''')""")
        verify_desktop(lab.release, t, chrome=True)
        lab.observe(t)
        failures = 0
        for i, stage in enumerate(("keydown", "paste", "beforeinput", "read", "rich", "limited")):
            facts = await lab.ask(session, f"""
stage = {stage!r}
field = p.locator('div' if stage == 'rich' else 'input')
field.fill('')
field.focus()
p.evaluate('''stage => {{
  window.counts = {{keydown:0,paste:0,beforeinput:0,input:0}}
  window.stage = stage
  if (stage === 'limited') document.querySelector('input').maxLength = 2
}}''', stage)
marker = 'é東京' + str({i})
start = time.monotonic()
paste_text(marker)
ms = round((time.monotonic() - start)*1000)
value = field.inner_text() if stage == 'rich' else field.input_value()
restored = subprocess.check_output(clip + ['-o']) == b'previous'
expected = marker[:2] if stage == 'limited' else marker
log(json.dumps([ms, value == expected, value == 'previous', restored,
                *p.evaluate('() => Object.values(counts)')]))""")
            ms, exact, old, restored, *events = json.loads(facts)
            ok = exact and restored and not old and events == [1, 1, 1, 1]
            lab.event("delayed-input", case=i, helper_ms=ms, exact=int(exact), old=int(old), restored=int(restored),
                      down=events[0], paste=events[1], before=events[2], entered=events[3])
            failures += int(not ok)
    lab.stop(t)
    require(not failures, "incorrect or repeated browser paste")


async def worker_exit(lab):
    """Kill an idle worker after an input batch. Observe the same X server directly."""
    from Xlib import X

    t = lab.new("gesture")
    async with lab.connect(t) as session:
        await lab.ask(session, "pyautogui.keyDown('shift'); pyautogui.mouseDown()")
        display, _ = verify_desktop(lab.release, t)
        with patch.dict(os.environ, XAUTHORITY=str(runtime(t) / "Xauthority")):
            observer = Display(display)
        with closing(observer):
            def held():
                button = observer.screen().root.query_pointer().mask & X.Button1Mask
                return any(observer.query_keymap()), bool(button)

            require(held() == (True, True), "no interrupted gesture")
            await lab.interrupt(t)
            result = await lab.ask(session, "log('ready')")
            key, button = held()
            lab.event("agent-gesture", key=int(key), button=int(button))
            require(held() == (False, False) and "reset" in result and result.endswith("ready"),
                    "worker death left stuck input")
            lab.command(t, "handoff", "synthetic")
            try:
                with viewer_input(observer) as active:
                    await lab.interrupt(t)
                    require("release" in await lab.ask(session, "log(1)", error=True), "lost takeover")
                    require(active() == (True, True), "worker death released viewer input")
            finally:
                lab.command(t, "release")
    lab.stop(t)


async def disconnected(lab):
    """The display survives the client. Verify both sides of a clean disconnect."""
    from Xlib import X

    t = lab.new("end")
    lab.command(t, "start")
    display, _ = verify_desktop(lab.release, t, worker=False)
    lab.observe(t)
    with patch.dict(os.environ, XAUTHORITY=str(runtime(t) / "Xauthority")):
        observer = Display(display)
    with closing(observer):
        def held():
            return any(observer.query_keymap()), bool(observer.screen().root.query_pointer().mask & X.Button1Mask)

        async with lab.connect(t) as session:
            await lab.ask(session, "pyautogui.keyDown('shift'); pyautogui.mouseDown()")
            require(held() == (True, True), "gesture missing")
        key, button = held()
        lab.event("client-exit", key=int(key), button=int(button))
        require(not key and not button, "client disconnect left stuck input")
        async with lab.connect(t) as active:
            require(await lab.ask(active, "log(windows())") == "No app windows.", "reattach")
            async with lab.connect(t) as spare:
                await lab.ask(spare, "log(1)")
                await lab.ask(active, "pyautogui.keyDown('shift'); pyautogui.mouseDown()")
            require(held() == (True, True), "other client released gesture")
            async with lab.connect(t) as spare:
                await lab.ask(spare, "log(windows())")
            require(held() == (True, True), "a read was mistaken for input")
            async with lab.connect(t) as spare:
                await lab.ask(spare, "raise ValueError('read failed')", error=True)
            require(held() == (True, True), "read error released another gesture")
            async with lab.connect(t) as spare:
                await lab.ask(spare, "import os; os._exit(3)", error=True)
            require(held() == (True, True), "reader death released another gesture")
            async with lab.connect(t) as spare:
                await lab.ask(spare, "pyautogui.keyDown('ctrl'); pyautogui.mouseDown(button='right')")
            require(held() == (True, True), "second drag interrupted the first")
            lab.command(t, "handoff", "synthetic")
        try:
            require(held() == (True, True), "disconnect released viewer input")
        finally:
            lab.command(t, "release")
        async with lab.connect(t) as session:
            state = await lab.ask(session, """from Xlib import X, display as xd
observer = xd.Display()
log(any(observer.query_keymap()), bool(observer.screen().root.query_pointer().mask & X.Button1Mask))
observer.close()""")
            require(state == "False False", "first batch inherited a disconnected drag")
        require(held() == (False, False), "release failed")
        # Closing the owner while another batch reads the desktop must
        # leave the reader intact and eventually release the gesture.
        async with lab.connect(t) as reader:
            await lab.ask(reader, "log(windows())")
            async with lab.connect(t) as owner:
                await lab.ask(owner, "pyautogui.keyDown('shift'); pyautogui.mouseDown()")
                require(held() == (True, True), "missing gesture")
                mark = HOME / f"{t}-reader"
                resume = HOME / f"{t}-resume"
                pending = asyncio.create_task(lab.ask(reader, f"""import os
open({str(mark)!r}, 'w').close()
while not os.path.exists({str(resume)!r}): time.sleep(.02)
log(windows())"""))
                await until(mark.is_file)
            during = held()
            resume.touch()
            require(await pending == "No app windows." and during == (True, True), "reader interrupted")
            await until(lambda: held() == (False, False), timeout=3)
    lab.stop(t)


async def viewer_timeout(lab):
    """A deadline that expires before the guard must leave takeover input alone."""
    t = lab.new("viewer")
    lab.command(t, "start")
    async with lab.connect(t, OWNDESK_CALL_SECONDS="3") as session:
        require(await lab.ask(session, "log(windows())") == "No app windows.", "wrong desktop")
        display, _ = verify_desktop(lab.release, t)
        group = lab.observe(t)
        pid = worker_pid(group, lab.release)
        with patch.dict(os.environ, XAUTHORITY=str(runtime(t) / "Xauthority")):
            observer = Display(display)
        with closing(observer):
            lab.command(t, "handoff", "synthetic")
            try:
                with paused(pid, group, str(lab.release / "mcp/worker.py")), viewer_input(observer) as held:
                    await until(lambda: state(pid) == "T")
                    error = await lab.ask(session, "log('unexpected')", error=True)
                    require("3 s" in error, "did not reach deadline")
                    key, button = held()
                    lab.event("viewer-input", key=int(key), button=int(button))
                    require(key and button, "agent cleanup released viewer input")
                lab.command(t, "handoff-active")
                require("release" in await lab.ask(session, "log(1)", error=True), "lost takeover")
            finally:
                lab.command(t, "release")
        require((await lab.ask(session, "log(7)")).endswith("7"), "input did not resume")
    lab.stop(t)


async def launch_locks(lab):
    """Observation should release input at acceptance and keep the batch protected."""
    t = lab.new("launch")
    path = STATE / token(t)
    marker = HOME / (t + ".ready")
    async with lab.connect(t) as session:
        require(await lab.ask(session, "log(windows())") == "No app windows.", "wrong desktop")
        verify_desktop(lab.release, t)
        lab.observe(t)
        pending = asyncio.create_task(lab.ask(session, f"log(launch('/usr/bin/touch', {str(marker)!r}, wait=2))"))
        try:
            await until(marker.is_file, timeout=5)
            await asyncio.sleep(.2)
            with (path / "input.lock").open() as fd:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with (path / "batch.lock").open() as fd:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    pass
                else:
                    raise AssertionError("lost batch lock")
            require(not pending.done(), "window observation already ended")
        finally:
            result = await pending
        require("No new app window" in result, "missing window timeout")
    lab.stop(t)


async def recording(lab):
    t = lab.new("record")
    lab.command(t, "start")
    group = lab.observe(t)
    path = Path(lab.command(t, "record", "start"))
    pid = member(group, "ffmpeg")
    fd = os.pidfd_open(pid)
    try:
        require(str(path) in argv(pid) and pid in pids(group), "wrong recorder")
        signal.pidfd_send_signal(fd, signal.SIGKILL)
    finally:
        os.close(fd)
    await until(lambda: state(pid) in ("Z", None))
    await asyncio.sleep(1)
    lab.event("retained-recorder", zombie=int(state(pid) == "Z"))
    require(state(pid) is None, "dead recorder retained between requests")
    second = lab.command(t, "record", "start")
    require(second != str(path) and lab.command(t, "record", "start") == second, "duplicate recorder")
    require(lab.command(t, "record", "stop") == second, "record stop mismatch")
    result = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", second, "-f", "null", "-"],
                            capture_output=True, timeout=8)
    lab.event("interrupted-video", invalid_left=int(path.exists()), decoded=int(result.returncode == 0))
    require(not path.exists() and not result.returncode, "corrupt video retained")
    lab.stop(t)


async def seeding(lab):
    login = lab.new(login=True)
    t = lab.new("copy")
    lab.command(login, "start")
    parent = lab.observe(login).parent
    lab.stop(login)
    source = DATA / token(login) / "chrome/Default"
    pad = source / "Synthetic"
    pad.mkdir()
    for i in range(1024):
        (pad / str(i)).write_text("test")
    # Ensure a real preferences update is pending, even with idempotent defaults.
    (source / "Preferences").write_text('{"sync":{"requested":true}}')
    old = (source / "Preferences").stat()
    start = asyncio.create_task(asyncio.to_thread(lab.command, t, "start"))
    group = parent / unit(t)
    script = str(lab.release / "lib/chrome-seed.py")
    pid = await until(lambda: member(group, script))
    with paused(pid, group, script):
        await until(lambda: state(pid) == "T")
        reopen = asyncio.create_task(asyncio.to_thread(lab.command, login, "start"))
        await until(lambda: properties(unit(login), "ActiveState")["ActiveState"] in ("activating", "active"))
        await asyncio.wait([reopen], timeout=4)
        changed = not os.path.samestat(old, (source / "Preferences").stat())
        crossed = is_active(login) or changed
    await asyncio.gather(start, reopen)
    lab.event("login-race", overlapping=int(crossed))
    require(not crossed, "login changed during copy")
    require((DATA / token(t) / "chrome/Default/Synthetic/1023").read_text() == "test", "incomplete seed")
    lab.stop(t)
    lab.stop(login)


async def destination(lab):
    # An existing directory alias must not let a new start rewrite a sibling's preferences.
    other, thread = lab.new("existing"), lab.new("alias")
    owner = DATA / token(other) / "chrome"
    saved = owner / "Default" / "Preferences"
    saved.parent.mkdir(parents=True)
    contents = '{"browser":{"synthetic":true}}'
    saved.write_text(contents)
    original = saved.stat()
    root = DATA / token(thread)
    root.mkdir()
    alias = root / "chrome"
    alias.symlink_to(owner, target_is_directory=True)
    result = subprocess.run([lab.cli, "start"], env=dict(os.environ, AGENT_DESKTOP_ID=thread),
                            capture_output=True, timeout=60)
    changed = saved.read_text() != contents or not os.path.samestat(original, saved.stat())
    lab.event("destination-link", launched=int(is_active(thread)), changed=int(changed))
    require(result.returncode != 0 and not is_active(thread) and not changed, "followed sibling alias")
    alias.unlink()
    lab.command(thread, "start")
    lab.stop(thread)
    require(saved.read_text() == contents, "existing profile changed")


async def stale(lab):
    t = lab.new("stale")
    old = dict(item.split("=", 1) for item in lab.command(t, "_env").split("\0") if item)
    root = runtime(t)
    previous = (root / "lease").stat()
    display = (root / "display").read_text().splitlines()[0]
    lab.stop(t)
    # Simulate a server crash at our own last display. Never overwrite an existing lock/socket.
    number = display[1:]
    lock = Path(f"/tmp/.X{number}-lock")
    peer = f"/tmp/.X11-unix/X{number}"
    with subprocess.Popen(["true"]) as dead:
        dead.wait()
    with lock.open("x") as file:
        file.write(f"{dead.pid:10d}\n")
        file.flush()
        with socket.socket(socket.AF_UNIX) as owner:
            owner.bind(peer)
            before = os.stat(peer)
            other = lab.new("occupied")
            require(not lab.command(other, "start").startswith(f"DISPLAY={display} "),
                    "reused a bound display before listen")
            owner.listen()
            require(os.path.samestat(before, os.stat(peer)), "replaced a bound display")
            lab.stop(other)
        # Closing the server above leaves the pair behind like a crash.
        desc = lab.command(t, "start")
        require(desc.startswith(f"DISPLAY={display} "), "stale reservation")
        require(not os.path.samestat(os.fstat(file.fileno()), lock.stat()), "stale X lock survived")
    lab.command(t, "_guard", status=4, AGENT_DESKTOP_EXPECTED_LEASE=f"{previous.st_dev}:{previous.st_ino}",
                AGENT_DESKTOP_EXPECTED_DISPLAY=display)
    async with lab.connect(t) as session:
        # Run exactly the late cleanup an interrupted front would issue.
        # The display number and authority path both belong to a new session now.
        await lab.ask(session, "pyautogui.keyDown('ctrl'); pyautogui.mouseDown()")
        release = lab.release / "mcp/worker.py"
        subprocess.run([lab.release / "mcp/.venv/bin/python", "-B", release, "release"], env=old,
                       capture_output=True, timeout=5, check=True)
        held = await lab.ask(session, """from Xlib.display import Display
from Xlib import X
conn = Display()
log(any(conn.query_keymap()), bool(conn.screen().root.query_pointer().mask & X.Button1Mask))
conn.close()
pyautogui.mouseUp()
pyautogui.keyUp('ctrl')""")
        lab.event("stale-cleanup", preserved=int(held == "True True"))
        require(held == "True True", "old cleanup released input on a restarted display")
    lab.stop(t)


async def routing(lab):
    # Some applications change process-wide GUI environment variables. The MCP helpers
    # must reject a different display, even if it has a valid same-uid Xauthority file.
    a, b = lab.new("route"), lab.new("route")
    left, right = HOME / (a + ".txt"), HOME / (b + ".txt")
    async with lab.connect(a) as first, lab.connect(b) as second:
        await open_probe(lab, first, left, COLORS[0])
        await open_probe(lab, second, right, COLORS[1])
        root = runtime(b)
        display = (root / "display").read_text().splitlines()[0]
        lab.observe(a)
        lab.observe(b)
        code = f"""import os
saved = {{k: os.environ[k] for k in ('DISPLAY', 'XAUTHORITY')}}
def redirect():
    os.environ.update(DISPLAY={display!r}, XAUTHORITY={str(root / 'Xauthority')!r})
redirect()
try:
    try:
        log(screenshot().getpixel((640,450))[:3])
    except RuntimeError:
        log('blocked')
    try:
        paste_text('misdirected')
    except RuntimeError:
        log('blocked')
finally:
    os.environ.update(saved)"""
        result = await lab.ask(first, code)
        captured = result.splitlines()[0] == str(tuple(bytes.fromhex(COLORS[1])))
        await lab.ask(second, "pyautogui.keyDown('ctrl')")
        await lab.ask(first, "pyautogui.keyDown('shift'); redirect(); raise ValueError('test')", error=True)
        held = """from Xlib.display import Display
conn = Display()
log(any(conn.query_keymap()))
conn.close()"""
        stuck = await lab.ask(first, "os.environ.update(saved)\n" + held + "\npyautogui.keyUp('shift')")
        other = await lab.ask(second, held + "\npyautogui.keyUp('ctrl')")
        lab.event("ambient-x11", wrong_screen=int(captured), wrong_file=int(bool(right.read_text())),
                  stuck=int(stuck != "False"), other_released=int(other != "True"))
        require(result.splitlines() == ["blocked", "blocked"] and not right.read_text() and not left.read_text(),
                "wrong display accepted")
        require(stuck == "False" and other == "True", "input released on wrong screen")
    lab.stop(b)
    lab.stop(a)


async def xcrash(lab):
    # A real server crash leaves both the pathname socket and the X lock.
    # Requiring cleanup before the next allocation catches a stale display
    # even if a later desktop could recover it.
    other = lab.new("survivor")
    lab.command(other, "start")
    sibling = verify_desktop(lab.release, other, worker=False)
    t = lab.new("xcrash")
    lab.command(t, "start")
    group = lab.observe(t)
    display, _ = verify_desktop(lab.release, t, worker=False)
    number = display[1:]
    lock = Path(f"/tmp/.X{number}-lock")
    sock = Path(f"/tmp/.X11-unix/X{number}")
    pid = int(lock.read_text())
    fd = os.pidfd_open(pid)
    try:
        require(pid in pids(group) and display in argv(pid) and sock.is_socket()
                and Path(f"/proc/{pid}/exe").samefile("/usr/bin/Xtigervnc"), "server identity")
        signal.pidfd_send_signal(fd, signal.SIGKILL)
    finally:
        os.close(fd)
    await until(lambda: properties(unit(t), "ActiveState")["ActiveState"] in ("inactive", "failed"),
                timeout=30)
    lab.event("after-xcrash", lock=int(lock.exists()), socket=int(sock.is_socket()),
              runtime=int(runtime(t).exists()), group=int(group.exists()))
    if properties(unit(t), "ActiveState")["ActiveState"] == "failed":
        ctl("reset-failed", unit(t))
    lab.stopped(t)
    require(verify_desktop(lab.release, other, worker=False) == sibling, "another display changed")
    lab.command(other, "shot")
    lab.stop(other)


async def reaping(lab):
    # Probe the idle front without sending the call that resumes a GUI task.
    thread = lab.new("reaping")
    async with lab.connect(thread) as session:
        await lab.ask(session, "previous = True")
        pid = await lab.interrupt(thread)
        await until(lambda: not Path(f"/proc/{pid}").exists())
        require(is_active(thread), "lost desktop on worker death")
        answer = await lab.ask(session, "log('previous' in globals())")
        require("worker stopped" in answer and answer.endswith("False"), "missing worker reset")
    lab.stop(thread)


async def calc(lab):
    # The blinded pilot found missing coordinates on Calc's PDF button.
    # Require a real click through the text tree, also after moving the sheet.
    from gui import Driver, inputs

    t = lab.new("toolbar")
    root = HOME / t
    root.mkdir()
    path, allowed, *_ = inputs("office", 742936, root)
    async with lab.connect(t) as session:
        driver = Driver(lab, t, session, allowed, "")
        await driver.launch(("libreoffice", "--calc", str(path)), path.name)
        verify_desktop(lab.release, t)
        lab.observe(t)
        points = set()
        for moved in (False, True):
            if moved:
                # Clear the hover tooltip left by the first click before
                # moving the toolbar. Covered points must remain hidden.
                await lab.ask(session, """
pyautogui.moveTo(1200,700)
subprocess.run(["wmctrl","-r",":ACTIVE:","-b","remove,maximized_vert,maximized_horz"],check=True)
time.sleep(.3)
subprocess.run(["wmctrl","-r",":ACTIVE:","-e","0,70,91,1000,550"],check=True)
time.sleep(.5)""")
            await driver.focus(path.name)
            for _ in range(5):
                tree = await driver.send("log(ui(max_lines=250))")
                button = re.search(r'Export Directly as PDF".*?\((\d+), (\d+)\)', tree)
                if button:
                    break
                await asyncio.sleep(.2)
            lab.event("calc-read", moved=int(moved), button=int(bool(button)),
                      available=int('Export Directly as PDF' in tree), points=tree.count(', '),
                      sheet=int('table cell "A1"' in tree), lines=len(tree.splitlines()))
            require(button, "missing toolbar point")
            x, y = int(button[1]), int(button[2])
            _, image = await driver.send("view(0)", image=True)
            glyph = image.convert("RGB").crop((x-12, y-12, x+13, y+13))
            require(sum(r > 145 and r-g > 65 and r-b > 65 for r, g, b in glyph.getdata()) >= 4, "wrong glyph")
            points.add((x, y))
            await driver.send(f"pyautogui.click({x}, {y})")
            await driver.focus("export", timeout=6)
            await driver.key("esc")
            await driver.focus(path.name)
        require(len(points) == 2, "sheet never moved")
    lab.stop(t)


async def calc_import(lab, *, dialog=True):
    # The pilot found Calc recovering a document after a long import dialog.
    # A valid file alone is insufficient. Read the sheet again and keep editing.
    from gui import Driver, inputs, paste
    from tasks import grade

    t = lab.new("import")
    root = HOME / t
    root.mkdir()
    path, allowed, _, items, *_ = inputs("office", 742936, root)
    rows = ["item\tqty\trate\tcost"]
    rows += [f"{k}\t{q}\t{r}\t=B{i}*C{i}" for i, (k, q, r) in enumerate(items, 2)]
    rows.append(f"total\t\t\t=SUM(D2:D{len(items)+1})")
    async with lab.connect(t) as session:
        d = Driver(lab, t, session, allowed, "")
        await d.launch(("libreoffice", "--calc", str(path)), path.name)
        verify_desktop(lab.release, t)
        lab.observe(t)

        async def observe():
            require("recovery" not in (await d.send("log(windows())")).lower(), "document recovery")
            tree = await d.send("log(ui(max_lines=250))")
            require("timed out" not in tree and "unavailable" not in tree, "Calc read failed")
            return tree

        async def sheet():
            for _ in range(5):
                if 'table cell "A1"' in await observe():
                    return
                await asyncio.sleep(.25)
            raise AssertionError("no readable sheet")

        await sheet()
        await d.send(paste("\n".join(rows)))
        await d.focus("text import")
        if dialog:
            tree = await observe()
            require('"Evaluate formulas" [checked]' in tree and '"Tab" [checked]' in tree, "import settings")
        await asyncio.sleep(25 if dialog else 8)
        await d.key("enter")
        await d.focus(path.name)
        await asyncio.sleep(1)
        await d.key("ctrl", "s")
        await observe()
        await until(lambda: path.stat().st_size > 2500)
        await sheet()
        grade.cells(grade.sheet(path), items)
        # A blind player pressed Enter, then pasted a full workbook one row low.
        # A bounded tree must identify the active cell outside the first row.
        await d.key("ctrl", "home")
        await d.key("down")
        for _ in range(4):
            tree = await observe()
            cell = next((line for line in tree.splitlines() if 'table cell "A2"' in line), "")
            lab.event("sheet-focus", shown=int(bool(cell)), focused=int("focused" in cell),
                      correct=int(items[0][0] in cell), cells=tree.count("table cell "),
                      export=int("Export Directly as PDF" in tree), length=len(tree.splitlines()))
            if "focused" in cell and items[0][0] in cell:
                break
            await asyncio.sleep(.25)
        else:
            raise AssertionError("hidden or wrong active cell")
        # The first horizontal sample still has to cover a visible I1.
        await d.key("ctrl", "home")
        await d.send("\n".join(["pyautogui.press('right')"] * 8))
        for _ in range(4):
            tree = await observe()
            cell = next((line for line in tree.splitlines() if 'table cell "I1"' in line), "")
            lab.event("sheet-width", focused=int("focused" in cell), shown=int(bool(cell)),
                      cells=tree.count("table cell "), lines=len(tree.splitlines()))
            if "focused" in cell:
                break
            await asyncio.sleep(.25)
        else:
            raise AssertionError("lost the right side of the first row")
        require("recovery" not in (await d.send("log(windows())")).lower(), "lost sheet")
        await d.focus(path.name)
    lab.stop(t)
    grade.cells(grade.sheet(path), items)


async def calc_saved(lab):
    await calc_import(lab, dialog=False)


async def rich_clipboard(lab):
    """Disconnect the agent with a pending edit and an independent rich clipboard."""
    from lab import no_locks

    t = lab.new("rich")
    lock = DATA / token(t) / "chrome/SingletonLock"

    def read():
        # Ask the X server from a separate process. Keep all bytes local.
        env = dict(os.environ, DISPLAY=display, XAUTHORITY=str(runtime(t) / "Xauthority"))

        def get(target):
            return subprocess.check_output(["xclip", "-o", "-selection", "clipboard", "-target", target],
                                           stderr=subprocess.DEVNULL, env=env, timeout=5)

        metadata = {"TARGETS", "TIMESTAMP", "MULTIPLE", "SAVE_TARGETS", "INCR",
                    "DELETE", "INSERT_SELECTION", "INSERT_PROPERTY"}
        return {k: get(k) for k in get("TARGETS").decode().splitlines() if k not in metadata}

    def grade():
        current = read()
        require(all(current.get(k) == v for k, v in saved.items()), "lost clipboard target")

    async with lab.connect(t) as s:
        await lab.ask(s, """
origin = browser()
origin.set_content('<div contenteditable><strong>Shipment 東京</strong></div>')
note = origin.context.new_page()
note.set_content('<textarea></textarea>')
origin.bring_to_front()
rich = origin.locator('div')
rich.press('Control+a')
rich.press('Control+c')
note.bring_to_front()
target = note.locator('textarea')
target.focus()
""")
        display, bus = verify_desktop(lab.release, t, chrome=True)
        pid = lock.readlink()
        group = lab.observe(t)
        saved = read()
        require(saved.get("UTF8_STRING") == "Shipment 東京".encode() and b"<strong" in saved.get("text/html", b""),
                "missing rich copy")
        result = await lab.ask(s, "paste_text('Édition 行'); log(target.input_value())")
        require(result == "Édition 行", "wrong paste")
        grade()
    no_locks(t)
    require(not member(group, str(lab.release / "mcp/worker.py")), "worker left behind")
    lab.command(t, "handoff", "synthetic")
    lab.command(t, "handoff-active")
    grade()
    lab.command(t, "release")
    async with lab.connect(t) as s:
        result = await lab.ask(s, """
pages = browser().context.pages
assert len(pages) == 2
note, = (p for p in pages if p.locator('textarea').count())
log(note.locator('textarea').input_value())
""")
        require(result == "Édition 行", "lost pending edit")
        require(lock.readlink() == pid and verify_desktop(lab.release, t, chrome=True) == (display, bus),
                "replaced session")
        grade()
    lab.stop(t)


async def tabs(lab):
    # Run separately so the forced renderer exit never distorts the
    # performance trace or its profile writes, process counts and shutdown.
    from browser import open_tabs, transact
    from tasks import catalog

    t = lab.new("web")
    path = HOME / "Downloads" / f"{t}-0.csv"
    with catalog.shop() as (url, records):
        async with lab.connect(t) as session:
            await open_tabs(lab, session, url, 0, path, 0)
            verify_desktop(lab.release, t, chrome=True)
            lab.observe(t)
            await transact(lab, session, 0, 0)
            catalog.verify(records, 1, 1)
            reply = await lab.ask(session, f"""
probe = ctx.new_page()
probe.goto({url + '/compat/'!r})
probe.evaluate('''async () => {{
  await navigator.serviceWorker.register('/compat/sw.js')
  await navigator.serviceWorker.ready
}}''')
probe.wait_for_function("!!navigator.serviceWorker.controller", timeout=10000)
log(probe.evaluate("fetch('from-worker').then(r=>r.text())"))
probe.get_by_role('textbox').fill('City 東京')
with probe.expect_popup() as opened:
    probe.get_by_role("link").click()
popup = opened.value
popup.wait_for_url({url + '/notes'!r})
popup.get_by_text('Ready').wait_for()
log(popup.get_by_label('Instructions').input_value())
popup.close()
log(probe.get_by_role('textbox').inner_text())
""")
            saved = catalog.receipt(catalog.order(0, 0))
            require(reply.splitlines() == ["active", saved, "City 東京"], "service worker, draft or editing")
            _, image = await lab.ask(session, f"""
probe.goto({url + '/shape.pdf'!r})
probe.bring_to_front()
limit = time.monotonic() + 8
while time.monotonic() < limit:
    small = screenshot().convert('RGB').resize((128, 80), resample=0)
    if sum(n for n, (r,g,b) in small.getcolors(128*80) if r>225 and b>225 and g<30)>250:
        break
    time.sleep(.1)
view(0)
probe.close()
""", image=True)
            colors = image.convert("RGB").getcolors(1280*800)
            require(sum(n for n, (r,g,b) in colors if r>225 and b>225 and g<30) > 24000, "Chrome PDF viewer")
            await lab.ask(session, "notes.bring_to_front(); notes.get_by_label('Instructions').focus()")
            for _ in range(4):
                tree = await lab.ask(session, "log(ui(max_lines=250))")
                if "Instructions" in tree and "Save draft" in tree:
                    break
                await asyncio.sleep(.25)
            else:
                raise AssertionError("Chrome controls absent from the native tree")
            lab.event("web-controls-ok")
            # Kill just the synthetic chart renderer. The same-origin editor
            # must preserve even a pending change that was never saved.
            value = await lab.ask(session, """
from playwright.sync_api import Error
notes.get_by_label('Instructions').fill('pending amendment')
events = []
watch = ctx.browser.new_browser_cdp_session()
watch.send('Target.setDiscoverTargets', {'discover': True})
for index, tab in enumerate([p, sales, notes]):
    tab.on('crash', lambda t, i=index: events.append(i))
try:
    sales.goto("chrome://kill", timeout=3000)
except Error:
    pass
limit = time.monotonic()+5
while 1 not in events and time.monotonic() < limit:
    watch.send("Browser.getVersion")
    time.sleep(.05)
watch.detach()
log(notes.get_by_label('Instructions').input_value(timeout=2500))
log(p.locator('output').inner_text())
log(events)
log(len(crashes))
""")
            require(value.splitlines() == ["pending amendment", saved, "[1]", "1"], "collateral renderer loss")
            catalog.verify(records, 1, 1)
    lab.stop(t)


async def tab_reselection(lab):
    """An existing Chrome tab is still rendering when its neighbor closes."""
    t = lab.new("reselect")
    async with lab.connect(t) as session:
        await lab.ask(session, """initial = browser()
pending = initial.context.new_page()
pending.set_content('<label>Notes<textarea></textarea></label>')
pending.get_by_label('Notes').fill('unfinished · 東京')
initial.close()
assert initial.is_closed()
""")
        verify_desktop(lab.release, t, chrome=True)
        lab.observe(t)
        # A bounded long task on the only remaining renderer. Select it
        # once. A timeout must not silently replace the busy page.
        reply = await lab.ask(session, """
pending.evaluate('''() => {
  window.deliveries = 0
  setTimeout(() => {
    const deadline = performance.now() + 3000
    while (performance.now() < deadline) {}
    deliveries += 1
  }, 10)
}''')
time.sleep(.12)
selected = browser()
assert selected == pending and len(selected.context.pages) == 1
log(selected.get_by_label('Notes').input_value())
log(selected.evaluate('deliveries'))
""")
        require(reply.splitlines() == ['unfinished · 東京', '1'], "pending tab replaced")
    lab.stop(t)


async def page_cleanup(lab):
    """Keep references and callbacks usable when the viewer closes Chrome."""
    t = lab.new("cleanup")
    async with lab.connect(t) as session:
        await lab.ask(session, """saved = browser()
closed = []
saved.on('close', lambda tab: closed.append(tab))
assert 'chrome' in windows().splitlines()[0].lower()""")
        verify_desktop(lab.release, t, chrome=True)
        group = lab.observe(t)
        link = DATA / token(t) / "chrome" / "SingletonLock"
        pid = int(link.readlink().name.rsplit("-", 1)[-1])
        require(pid in pids(group), "wrong Chrome")
        await lab.ask(session, "pyautogui.hotkey('alt', 'f4')")
        await until(lambda: state(pid) is None and not os.path.lexists(link), timeout=15)
        # Cleanup after an external close is idempotent. Shutting down
        # Playwright early loses either this call or the close callback.
        require(await lab.ask(session, """saved.close()
log(saved.is_closed(), closed == [saved])""") == "True True", "lost Page cleanup")
        require(await lab.ask(session, "fresh = browser(); log(fresh is not saved and not fresh.is_closed())")
                == "True", "reopen")
        verify_desktop(lab.release, t, chrome=True)
    lab.stop(t)


async def test(lab):
    failures = []
    for scenario in (focus, worker_exit, disconnected, viewer_timeout, delayed_paste, launch_locks, recording, destination, seeding, stale, routing, reaping, xcrash,
                     calc, calc_import, calc_saved, tabs, page_cleanup, tab_reselection, rich_clipboard):
        lab.event(scenario.__name__)
        try:
            await scenario(lab)
        except Exception as exc:
            failures.append(exc)
            lab.event(scenario.__name__ + "-failed")
            lab.cleanup()
        else:
            lab.event(scenario.__name__ + "-ok")
    if failures:
        raise ExceptionGroup("fault checks", failures)


if __name__ == "__main__":
    run_lab(test, "faults")
