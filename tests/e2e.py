"""Acceptance on an idle host with two slots, including takeover through the viewer."""

import asyncio
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from PIL import Image

from protocol import call, client, png
from verify.runtime import DATA, STATE, cgroup, ctl, run_cli, thread_env, token, unit, verify_desktop

release = Path(sys.argv[1])
server = release / "mcp/server.py"
ids = [f"owndesk-test-{uuid4().hex}" for _ in range(2)]
tokens = [token(thread) for thread in ids]
units = [unit(thread) for thread in ids]
profiles = [DATA / name for name in tokens]
states = [STATE / name for name in tokens]


def cli(index, *args, status=0):
    proc = run_cli(release / "bin/agent-desktop", ids[index], *args, t3=True, timeout=60)
    assert proc.returncode == status, (args[0], proc.returncode, status)
    return proc.stdout.strip()


def type_in_viewer(url):
    """Act as the human: type into the page's field through the noVNC viewer."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        # Use the same packaged Chrome as the X11 side. Keep the observer independent of GUI variables.
        env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "XDG_RUNTIME_DIR") if k in os.environ}
        browser = playwright.chromium.launch(channel="chrome", headless=True, env=env, chromium_sandbox=True)
        page = browser.new_page(viewport={"width": 1300, "height": 900})
        page.goto(url)
        canvas = page.locator("canvas").first
        canvas.wait_for(state="visible", timeout=20000)
        # Require the intended desktop and an acknowledgement over the real RFB connection.
        painted = """expected => {
            const c = document.querySelector('canvas');
            if (!c || c.width !== 1280 || c.height !== 800) return false;
            const rgb = c.getContext('2d').getImageData(640,450,1,1).data;
            return expected.every((v, i) => Math.abs(rgb[i] - v) < 30);
        }"""
        page.wait_for_function(painted, arg=[0, 0, 255], timeout=20000)
        box = canvas.bounding_box()
        # The field sits at (125, 151) on the 1280x800 desktop.
        page.mouse.click(box["x"] + box["width"] * 125 / 1280, box["y"] + box["height"] * 151 / 800)
        page.keyboard.type("owndesk", delay=120)
        page.wait_for_function(painted, arg=[0, 255, 0], timeout=10000)
        browser.close()


def png_file(path):
    with Image.open(path) as image:
        return image.size


async def initialize(session, index):
    token = tokens[index]
    color = ("red", "blue")[index]
    rgb = ((255, 0, 0), (0, 0, 255))[index]
    html = f"<title>{token}</title><body style='background:{color}'><input autofocus><br><textarea></textarea>"
    html += """<script>document.querySelector('input').oninput = e => {
        if (e.target.value === 'owndesk') document.body.style.background = 'lime'
    }</script>"""
    code = f"""import os, subprocess
from pathlib import Path
driver_env = ("NODE_OPTIONS", "MALLOC_ARENA_MAX", "NODE_COMPILE_CACHE")
options = [os.environ.get(key) for key in driver_env]
page = browser()
assert [os.environ.get(key) for key in driver_env] == options
page.goto({'data:text/html,' + html!r})
page.bring_to_front()
assert {token!r} in windows().splitlines()[0]
page.locator('input').focus(); paste_text('первый')  # Nothing owns the clipboard yet.
page.wait_for_function("document.querySelector('input').value == 'первый'", timeout=10000)
page.locator('input').fill('')
assert Path(os.environ['XDG_CONFIG_HOME']).parent == Path({str(profiles[index])!r})
assert {units[index]!r} in Path('/proc/self/cgroup').read_text()
subprocess.run(['xclip','-selection','clipboard'], input={token.encode()!r}, check=True,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
log(os.environ['DISPLAY'])
deadline = time.monotonic() + 20
while pyautogui.pixel(640, 450) != {rgb!r} and time.monotonic() < deadline:
    time.sleep(0.1)  # A cold Chrome maps its window before it paints.
view(0)"""
    display, image = await call(session, code)
    frame = png(image)
    assert frame.getpixel((640, 450))[:3] == rgb
    return display.text.strip()


async def run(work):
    assert cli(0, "list") == "No agent desktops running.", "Run on an idle test host."
    command = ctl("show", "-p", "ExecStart", "--value", units[0])
    executable = re.search(r"path=(.*?) ;", command)
    assert executable and Path(executable[1]).samefile(release / "bin/agent-desktop"), "Select the installed units first."
    assert not any(p.exists() for p in profiles + states)
    try:
        async with client(server, ids[1], NODE_OPTIONS="--max-semi-space-size=4") as b:
            async with client(server, ids[0]) as a:
                for session in (a, b):
                    assert [t.name for t in (await session.list_tools()).tools] == ["python"]
                assert cli(0, "list") == "No agent desktops running."
                displays = [await initialize(b, 1), await initialize(a, 0)]
                resources = [verify_desktop(release, thread, chrome=True) for thread in ids]
                assert displays[::-1] == [display for display, _ in resources]
                assert all(len(set(values)) == 2 for values in zip(*resources))
                print("PASS installed unit, binaries, limits, display, bus and browser ownership", flush=True)
                for index, session in enumerate((a, b)):
                    block, = await call(session, "log(subprocess.check_output(['xclip','-o','-selection','clipboard']).decode())")
                    assert block.text.strip() == tokens[index]
                groups = [cgroup(ctl("show", "-p", "ControlGroup", "--value", unit)) for unit in units]
                assert all(path.name == unit for path, unit in zip(groups, units))
            cli(0, "stop")
            assert not groups[0].exists() and groups[1].exists()
            block, = await call(b, "page.locator('input').focus(); paste_text('Zürich 東京'); time.sleep(0.5)\n"
                                "log(page.locator('input').input_value()); page.locator('input').fill('')\n"
                                "log(subprocess.check_output(['xclip','-o','-selection','clipboard']).decode())")
            assert block.text.split("\n")[:2] == ["Zürich 東京", tokens[1]], block.text  # Pasted, clipboard restored.
            block, = await call(b, "paste_text('é' * 70000); time.sleep(1); log(len(page.locator('input').input_value()))\n"
                                "page.locator('input').fill('')")
            assert block.text == "70000\n", block.text  # More than one argument could carry.
            block, = await call(b, "page.locator('textarea').focus(); paste_text('one\\ntwo\\nthree'); time.sleep(0.5)\n"
                                "log(repr(page.locator('textarea').input_value())); page.locator('input').focus()")
            assert block.text == "'one\\ntwo\\nthree'\n", block.text  # Every line of a paste arrives.
            cli(1, "record", "start")
            await call(b, "page.locator('input').fill('recorded'); page.locator('input').fill('')")
            video = cli(1, "record", "stop")
            assert cli(1, "shot", "--window").split()[-1] != "1280x800"  # Chrome's window, not the screen.
            frame = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", video, "-frames:v", "1",
                                             "-f", "image2pipe", "-c:v", "png", "-"])
            assert frame.startswith(b"\x89PNG\r\n\x1a\n")
            ready = work / "batch"
            batch = asyncio.create_task(call(b, f"Path({str(ready)!r}).touch(); time.sleep(1.5)"))
            async with asyncio.timeout(10):
                while not ready.exists():
                    await asyncio.sleep(.02)
            viewer = await asyncio.to_thread(cli, 1, "handoff", "Test human keyboard control")
            await batch
            await asyncio.to_thread(type_in_viewer, viewer)
            ctl("stop", f"agent-desktop-handoff@{tokens[1]}.service")
            blocked, = await call(b, "view(0)", error=True)
            assert "release" in blocked.text
            for args in (("shot",), ("open", "true"), ("record", "start")):
                cli(1, *args, status=3)
            cli(1, "release")
        async with client(server, ids[1]) as reattached:
            await call(reattached, f"assert {tokens[1]!r} in windows().splitlines()[0]; "
                       "page = browser(); assert page.locator('input').input_value() == 'owndesk'")
        # The documented takeover: a recording ends first, and the wait returns a screenshot.
        cli(1, "record", "start")
        env = thread_env(ids[1], t3=True)
        waiter = subprocess.Popen([release / "bin/agent-desktop", "handoff", "--view-only", "--wait", "--timeout", "60", "Second takeover"],
                                  env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        link = waiter.stdout.readline()
        assert "vnc.html" in link and "view_only=1" in link
        cli(1, "release")
        shot, notes = waiter.communicate(timeout=30)
        assert waiter.returncode == 0 and shot.strip().endswith(".png 1280x800"), (shot, notes)
        recorded = re.search(r"Screen recording stopped: (\S+\.mp4)", notes)
        assert recorded, notes
        frames = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                          "stream=nb_frames", "-of", "csv=p=0", recorded[1]], text=True)
        assert int(frames) > 0 and png_file(shot.split()[0]) == (1280, 800)
        cli(1, "stop")
        assert all(not path.exists() for path in groups)
    finally:
        for index, state in enumerate(states):
            marker = state / "thread-id"
            if marker.is_file() and marker.read_text().strip() == ids[index]:
                cli(index, "stop")
                if profiles[index].exists():
                    shutil.rmtree(profiles[index])
                shutil.rmtree(state)
    print("PASS two private threads, recording, interrupted human takeover, reattachment and scoped cleanup")


with TemporaryDirectory() as directory:
    asyncio.run(run(Path(directory)))
