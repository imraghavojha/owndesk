"""Interactive cutover acceptance on an idle host with two slots."""

import asyncio
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from protocol import call, client, png

release = Path(sys.argv[1])
server = release / "d-pyautogui/server.py"
ids = [f"owndesk-test-{uuid4().hex}" for _ in range(2)]
tokens = [sha256(name.encode()).hexdigest()[:12] for name in ids]
units = [f"agent-desktop@{token}.service" for token in tokens]
profiles = [Path.home() / ".local/share/agent-desktop" / token for token in tokens]
states = [Path.home() / ".local/state/agent-desktop" / token for token in tokens]


def ctl(*args):
    return subprocess.check_output(["systemctl", "--user", *args], text=True).strip()


def cli(index, *args, status=0):
    env = dict(os.environ, T3CODE_THREAD_ID=ids[index])
    env.pop("AGENT_DESKTOP_ID", None)
    proc = subprocess.run([release / "agent-desktop", *args], env=env, capture_output=True, text=True, timeout=60)
    assert proc.returncode == status, (args, proc.returncode, proc.stderr)
    return proc.stdout.strip()


async def initialize(session, index):
    token = tokens[index]
    color = ("red", "blue")[index]
    html = f"<title>{token}</title><body style='background:{color}'><input autofocus>"
    code = f"""import os, subprocess
from pathlib import Path
page = browser()
page.goto({'data:text/html,' + html!r})
page.bring_to_front()
assert {token!r} in windows().splitlines()[0]
assert Path(os.environ['XDG_CONFIG_HOME']).parent == Path({str(profiles[index])!r})
assert {units[index]!r} in Path('/proc/self/cgroup').read_text()
subprocess.run(['xclip','-selection','clipboard'], input={token.encode()!r}, check=True,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
log(os.environ['DISPLAY'])
view(0.3)"""
    display, image = await call(session, code)
    frame = png(image)
    assert frame.getpixel((640, 450))[:3] == ((255, 0, 0), (0, 0, 255))[index]
    return display.text.strip()


async def run(work):
    assert cli(0, "list") == "No agent desktops running.", "Run on an idle test host."
    command = ctl("show", "-p", "ExecStart", "--value", units[0])
    executable = re.search(r"path=(.*?) ;", command)
    assert executable and Path(executable[1]).samefile(release / "agent-desktop"), "Select the installed units first."
    assert not any(p.exists() for p in profiles + states)
    try:
        async with client(server, ids[1]) as b:
            async with client(server, ids[0]) as a:
                for session in (a, b):
                    assert [t.name for t in (await session.list_tools()).tools] == ["python"]
                assert cli(0, "list") == "No agent desktops running."
                assert await initialize(b, 1) != await initialize(a, 0)
                for index, session in enumerate((a, b)):
                    block, = await call(session, "log(subprocess.check_output(['xclip','-o','-selection','clipboard']).decode())")
                    assert block.text.strip() == tokens[index]
                groups = [Path("/sys/fs/cgroup" + ctl("show", "-p", "ControlGroup", "--value", unit)) for unit in units]
                assert all(path.name == unit for path, unit in zip(groups, units))
            cli(0, "stop")
            assert not groups[0].exists() and groups[1].exists()
            cli(1, "record", "start")
            await call(b, "page.locator('input').fill('recorded'); page.locator('input').fill('')")
            video = cli(1, "record", "stop")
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
            print(viewer, flush=True)
            input("Open the viewer, type owndesk into the page's field, then press Enter here. ")
            ctl("stop", f"agent-desktop-handoff@{tokens[1]}.service")
            blocked, = await call(b, "view(0)", error=True)
            assert "release" in blocked.text
            for args in (("shot",), ("click", "0", "0"), ("record", "start")):
                cli(1, *args, status=3)
            cli(1, "release")
        async with client(server, ids[1]) as reattached:
            await call(reattached, f"page = browser(); assert page.locator('input').input_value() == 'owndesk'; "
                       f"assert {tokens[1]!r} in windows().splitlines()[0]")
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
