import asyncio
from base64 import b64decode
from contextlib import asynccontextmanager, closing
from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
import time
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def client(server, thread, **extra):
    env = dict(os.environ, T3CODE_THREAD_ID=thread, **extra)
    env.pop("AGENT_DESKTOP_ID", None)
    params = StdioServerParameters(command=sys.executable, args=["-Bu", str(server)], env=env)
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


async def protocol(tmp):
    server = tmp / "mcp/server.py"
    server.parent.mkdir()
    shutil.copy(ROOT / "mcp/server.py", server)
    cli = tmp / "bin/agent-desktop"
    cli.parent.mkdir()
    cli.write_text("""#!/bin/bash
echo "$1" >> "$HOME/requests"
case $1 in
    _env) unset WAYLAND_DISPLAY; export XDG_SESSION_TYPE=x11 AGENT_DESKTOP_LEASE_ID=fixture XDG_RUNTIME_DIR="$HOME/xdg" DBUS_SESSION_BUS_ADDRESS=unix:path=/unused XDG_CONFIG_HOME="$HOME/config"; env -0 ;;
    _guard) [[ ! -e $HOME/paused ]] ;;
    _launch) pwd > "$HOME/launch-cwd"; exit 1 ;;
    *) exit 2 ;;
esac
""")
    cli.chmod(0o700)
    async with client(server, "protocol-test", HOME=str(tmp)) as session:
        tools = (await session.list_tools()).tools
        assert [tool.name for tool in tools] == ["python"] and len(tools[0].description.encode()) < 1200
        assert not (tmp / "requests").exists() and not (tmp / ".local").exists()
        lease = tmp / "lease"
        lease.touch()
        block, = await call(session, "value = 42; display(screenshot())")
        png(block)
        block, = await call(session, "log((value, windows(), ui()))")
        assert block.text.strip() == "(42, 'No app windows.', 'No matching app window.')"
        os.utime(lease, (1, 1))
        await call(session, "launch('missing')", error=True)
        assert (tmp / "launch-cwd").read_text().strip() == str(tmp)
        assert lease.stat().st_mtime > 1
        (tmp / "paused").touch()
        block, = await call(session, "raise AssertionError('must not execute')", error=True)
        assert "must not execute" not in block.text
        assert (tmp / "requests").read_text().splitlines()[-1] == "_guard"


def test_chrome_deadline():
    sys.path.insert(0, str(ROOT / "mcp"))
    import server

    process = ("42", 1, True)
    with (patch.object(server, "time") as clock,
          patch.object(server, "chrome_process", return_value=process),
          patch.object(server, "read_chrome_endpoint") as endpoint):
        clock.monotonic.side_effect = [0, 9]
        endpoint.side_effect = [None, "ws://ready"]
        assert server.chrome_endpoint() == "ws://ready"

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


def test_output_cap():
    import server

    result = server.run_code({"code": "print('x' * 100_000)"})
    text = result.content[0].text
    assert len(text) < 41_000 and "characters omitted" in text, len(text)


def test_launch_wait():
    import server

    with (patch.object(server, "desktop_command", return_value=subprocess.CompletedProcess([], 0)),
          patch.object(server, "window_lines") as read):
        read.side_effect = [{1: "old"}, {1: "renamed"}, {2: "new [focused]", 1: "renamed"}]
        assert server.launch("app") == "new [focused]"
        read.side_effect = None
        read.return_value = {1: "old"}
        assert server.launch("app", wait=.01) == "old\nNo new app window appeared within 0.01 seconds."
        read.reset_mock()
        assert server.launch("app", wait=0) is None
        read.assert_not_called()


def test_launch(tmp):
    args = ["/usr/bin/python3", ROOT / "lib/apps.py"]
    with subprocess.Popen([*args, "serve", tmp, tmp, "1280x800"]) as service:
        try:
            for _ in range(100):
                if (tmp / "apps.sock").is_socket():
                    break
                time.sleep(.02)
            # A launch acknowledgment must work without a readable display.
            env = dict(os.environ, DISPLAY="")
            def open_app(*command):
                return subprocess.run([*args, "open", tmp, "accept", *command], env=env, capture_output=True)
            assert open_app("/usr/bin/touch", tmp / "launched").returncode == 0
            for _ in range(100):
                if (tmp / "launched").exists():
                    break
                time.sleep(.01)
            assert (tmp / "launched").exists()
            assert open_app("/missing/owndesk-app").returncode != 0
            assert b"unavailable" in open_app("missing-owndesk.desktop").stderr
        finally:
            service.terminate()


def test_popup_coordinates():
    import server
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


def test_prune(tmp):
    sys.path.insert(0, str(ROOT / "lib"))
    from prune import prune
    root = tmp / ".local/share/agent-desktop"
    tokens = [f"{n:012x}" for n in range(7)]
    for token in tokens:
        profile = root / token
        profile.mkdir(parents=True)
        (profile / "nested").touch()
        for file in (profile / "nested", profile):
            os.utime(file, (1, 1))
    (root / tokens[1] / "nested").touch()
    runtime = tmp / f"agent-desktop-{tokens[2]}"
    runtime.mkdir()
    (runtime / "lease").touch()
    (root / tokens[4]).touch()
    (root / "ffffffffffff").symlink_to(root / tokens[1])
    (root / "other").mkdir()
    manager = tmp / "systemctl"
    manager.write_text(f'#!/bin/bash\ncase "${{!#}}" in *{tokens[3]}*) echo active;; *) echo inactive;; esac\n')
    manager.chmod(0o700)
    os.environ["PATH"] = str(tmp) + os.pathsep + os.environ["PATH"]
    prune(root, tmp, 7, True)
    assert all((root / t).is_dir() for t in tokens)
    alias = tmp / "profile root"
    alias.symlink_to(root, target_is_directory=True)
    mountinfo = f"1 0 0:1 / {root / tokens[6] / 'nested'} rw - tmpfs tmpfs rw"
    with patch.object(Path, "read_text", return_value=mountinfo):
        prune(alias, tmp, 7, False)
    assert {p.name for p in root.iterdir()} == {*tokens[1:5], tokens[6], "ffffffffffff", "other"}


if __name__ == "__main__":
    with TemporaryDirectory() as work:
        asyncio.run(protocol(Path(work)))
        test_chrome_deadline()
        test_output_cap()
        test_launch_wait()
        test_launch(Path(work))
        test_popup_coordinates()
        test_prune(Path(work))
    print("PASS protocol discovery, PNG, native text reads, persistence, launch errors, output cap, CLI arguments and retention")
