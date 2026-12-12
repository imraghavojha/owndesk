"""Installed X11 stress. Every synthetic input has an observer outside the MCP worker."""
import asyncio
from contextlib import AsyncExitStack
import os
from pathlib import Path
import subprocess
import time

from PIL import Image

from lab import HOME, STATE, elapsed, is_active, require, run_lab, runtime, until
from profiles import local_site, read
from runtime import ctl, properties, token, unit, verify_desktop

PROBE = str(Path(__file__).with_name("probe.py"))
COLORS = ("2056ad", "8e2468", "53a82c", "cc7629", "30a6b3", "7560d0", "bd4242", "718211")


def rgb(value):
    return tuple(bytes.fromhex(value))


async def open_probe(lab, session, path, color):
    title = await lab.ask(session, f"w = launch('/usr/bin/python3', {PROBE!r}, {str(path)!r}, {color!r}); log(w)")
    require(path.stem in title and "[focused]" in title, "probe focus")


async def grids(lab, count):
    lab.event("grid", count=count)
    ids = [lab.new("grid") for _ in range(count)]
    outputs = [HOME / (t + ".txt") for t in ids]
    cap = {"AGENT_DESKTOP_MAX": str(count)}
    async with AsyncExitStack() as stack:
        users = [await stack.enter_async_context(lab.connect(t, **cap)) for t in ids]
        # Race two CLIs for the same ID alongside MCP starts, including at full capacity.
        tasks = [open_probe(lab, s, p, c) for s, p, c in zip(users, outputs, COLORS)]
        tasks += [asyncio.to_thread(lab.command, ids[0], "start", **cap) for _ in range(2)]
        results = await asyncio.gather(*tasks)
        require(results[-1] == results[-2], "duplicate start")
        pairs = [verify_desktop(lab.release, t) for t in ids]
        require(all(len(set(column)) == count for column in zip(*pairs)), "resource collision")
        for thread in ids:
            lab.observe(thread)
        await asyncio.gather(*(lab.ask(s, f"""pyautogui.write({str(i)*4!r})
subprocess.run(['xclip','-selection','clipboard'],input={t.encode()!r},stdout=subprocess.DEVNULL,
               stderr=subprocess.DEVNULL,check=True)""") for i, (s, t) in enumerate(zip(users, ids))))
        for i, (s, t) in enumerate(zip(users, ids)):
            await until(lambda: outputs[i].read_text() == str(i)*4)
            label, frame = await lab.ask(s, """log(subprocess.check_output(['xclip','-o','-selection','clipboard']).decode())
view(0)""", image=True)
            require(label == t, "clipboard crossed threads")
            tree = await lab.ask(s, "log(ui())")
            require("text" in tree and str(i)*4 in tree, "wrong or unavailable accessibility tree")
            require(frame.getpixel((640, 450))[:3] == rgb(COLORS[i]), "MCP screenshot crossed threads")
            shot = lab.command(t, "shot", **cap).split()[0]
            with Image.open(shot) as screen:
                require(screen.size == (1280, 800) and screen.getpixel((640, 450))[:3] == rgb(COLORS[i]),
                        "CLI screenshot crossed threads")
            if count > 1:
                lease = (runtime(t) / "lease").stat()
                lab.command(t, "_guard", status=4, AGENT_DESKTOP_EXPECTED_LEASE=f"{lease.st_dev}:{lease.st_ino}",
                            AGENT_DESKTOP_EXPECTED_DISPLAY=pairs[(i+1) % count][0])
        if count == 2:
            await interruption(lab, users[0], outputs[0])
            await dialogs(lab, users[1], outputs[1])
            await folder(lab, users[1], ids[1])
            require("folder-" + ids[1] not in await lab.ask(users[0], "log(windows())"), "file manager crossed desktops")
            require(outputs[0].read_text() == "0000x" and outputs[1].read_text() == "1111", "lost work")
        await browsers(lab, ids, users)
        for i, output in enumerate(outputs):
            suffix = "x" if count == 2 and i == 0 else ""
            require(output.read_text() == str(i)*4 + suffix, "changed file while using Chrome")
    for t in ids:
        lab.stop(t)
    lab.event("grid-ok", count=count, inputs=4*count)


async def browsers(lab, ids, users):
    # Same site and cookie name in every browser. Read in reverse order
    # after all writes so even a transiently shared profile is observable.
    labels = [f"desk-{i}" for i in range(len(ids))]
    with local_site("grid", labels=labels) as site:
        await asyncio.gather(*(lab.ask(session, "page = browser()") for session in users))
        for thread, session, label in zip(ids, users, labels):
            verify_desktop(lab.release, thread, chrome=True)
            await read(lab, session, site, label, "/set/" + label)
        for thread, session, label in zip(reversed(ids), reversed(users), reversed(labels)):
            await read(lab, session, site, label)
            verify_desktop(lab.release, thread, chrome=True)
        require(len(site[1]) == 2*len(ids), "unexpected profile traffic")
        lab.event("browsers-ok", count=len(ids), reads=len(site[1]))


async def folder(lab, session, thread):
    # The desktop opens folders through this private D-Bus service.
    directory = HOME / ("folder-" + thread)
    directory.mkdir()
    title = await lab.ask(session, f"""import os
subprocess.run(["gdbus", "call", "--session", "--timeout", "10", "--dest", "org.xfce.FileManager",
    "--object-path", "/org/xfce/FileManager", "--method", "org.xfce.FileManager.DisplayFolder",
    {directory.as_uri()!r}, os.environ["DISPLAY"], ""], check=True, capture_output=True)
end = time.monotonic() + 8
while {directory.name!r} not in windows().splitlines()[0] and time.monotonic() < end:
    time.sleep(.05)
log(windows().splitlines()[0])""")
    require(directory.name in title and "[focused]" in title, "folder did not open")
    lab.event("file-manager-ok")


async def interruption(lab, s, output):
    lab.event("kill-worker")
    result = await lab.ask(s, """import os, signal
pyautogui.press('x')
pyautogui.keyDown('shift')
pyautogui.mouseDown()
os.kill(os.getpid(), signal.SIGKILL)""", error=True)
    require("exited during" in result, "uncertain input was retried")
    buttons = await lab.ask(s, """from Xlib.display import Display
from Xlib import X
x = Display()
log(any(x.query_keymap()), x.screen().root.query_pointer().mask & (X.Button1Mask|X.Button2Mask|X.Button3Mask))
x.close()""")
    require(buttons == "False 0" and output.read_text() == "0000x", "stuck input or duplicate action")


async def dialogs(lab, s, path):
    lab.event("dialogs")
    main = (await lab.ask(s, "log(windows())")).split()[0]
    info = await lab.ask(s, """pyautogui.press('f3')
log(windows())""")
    require("Transient test" in info.splitlines()[0], "focus did not move")
    tree = await lab.ask(s, f"log(ui({main!r}))")
    require("Activate or uncover" in tree, "unfocused coordinates")
    await lab.ask(s, "pyautogui.press('esc')")
    result = await lab.ask(s, """pyautogui.press('f2')
rows = windows()
assert 'Transient test' in rows.splitlines()[0]
vanished = rows.split()[0]
end = time.monotonic() + 5
while 'Transient test' in windows() and time.monotonic() < end:
    time.sleep(.02)
log(ui(vanished)); log(windows())""")
    require(result.startswith("No matching app window.") and path.stem in result and "[focused]" in result,
            "stale dialog")


async def queue(lab):
    a, b, c = [lab.new("queue") for _ in range(3)]
    settings = dict(AGENT_DESKTOP_EVICT_SECONDS="0", AGENT_DESKTOP_MAX="2")
    async with lab.connect(a) as first:
        await lab.ask(first, "sentinel = 79")
        async with lab.connect(b) as second:
            await lab.ask(second, "kept = 31")
            lab.command(b, "handoff", "synthetic")
            listener = f"agent-desktop-handoff@{token(b)}.service"
            ctl("stop", listener)
            lab.command(b, "handoff-active")
            require("release" in await lab.ask(second, "kept = 0", error=True), "takeover bypass")
            lab.command(c, "start", "--wait", "0", status=124, **settings)
            require(is_active(a) and is_active(b), "active eviction")
        # The viewer and agent are both gone. The human must still explicitly release control.
        os.utime(runtime(b) / "lease", (1, 1))
        lab.command(b, "_reap", "--only", token(b))
        lab.command(c, "start", "--wait", "1", status=124, **settings)
        require(is_active(a) and is_active(b), "lost pending takeover")
        lab.command(b, "handoff", "reattach")
        require(properties(listener, "ActiveState")["ActiveState"] == "active", "reattach viewer")
        lab.command(b, "release")
        async with lab.connect(b) as other:
            worker_pid = int(await lab.ask(other, "import os; log(os.getpid())"))
            started = time.monotonic()
            env = dict(os.environ, AGENT_DESKTOP_ID=c, **settings)
            proc = await asyncio.create_subprocess_exec(lab.cli, "start", "--wait", "20",
                                                       env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                async with asyncio.timeout(15):
                    notice = await proc.stderr.readline()
                    require(b"Waiting for a desktop slot" in notice and proc.returncode is None, "not queued")
                    require(await lab.ask(first, "log(sentinel)") == "79", "lost active work")
                    await asyncio.to_thread(lab.command, b, "stop")
                    free = time.monotonic()
                    proc_stat = Path(f"/proc/{worker_pid}/stat")
                    if proc_stat.exists():
                        remaining = proc_stat.read_text().rsplit(")", 1)[1].split()[0]
                        lab.event("dead-worker", zombie=int(remaining == "Z"))
                    require(not proc_stat.exists(), "worker must be reaped while MCP is still attached")
                    await proc.communicate()
                require(proc.returncode == 0 and is_active(c) and is_active(a), "queued start failed")
                lab.event("queue-ok", total_ms=elapsed(started), after_stop_ms=elapsed(free))
            finally:
                if proc.returncode is None:
                    proc.kill()
                    await proc.wait()
        lab.stopped(b)
        lab.stop(c)
    lab.stop(a)


async def test(lab):
    for count in (1, 2, 4, 8):
        await grids(lab, count)
    await queue(lab)


if __name__ == "__main__":
    run_lab(test, "isolation")
