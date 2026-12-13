"""Exercise the public stdio protocol without reusing the production decoder or server objects."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import select
import subprocess
import sys
from tempfile import TemporaryDirectory

SERVER = Path(__file__).resolve().parents[1] / "mcp/server.py"
VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")


@contextmanager
def connect(version):
    with TemporaryDirectory() as home:
        env = dict(os.environ, HOME=home, T3CODE_THREAD_ID="wire-test")
        env.pop("AGENT_DESKTOP_ID", None)
        process = subprocess.Popen([sys.executable, "-Bu", SERVER], env=env,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE)

        def send(method, params=None, serial=None):
            frame = dict(jsonrpc="2.0", method=method)
            if params is not None:
                frame["params"] = params
            if serial is not None:
                frame["id"] = serial
            process.stdin.write(json.dumps(frame).encode() + b"\n")
            process.stdin.flush()
            if serial is not None:
                assert select.select([process.stdout], [], [], 6)[0], "no MCP reply"
                reply = json.loads(process.stdout.readline())
                assert reply["jsonrpc"] == "2.0" and reply["id"] == serial
                return reply

        try:
            send("notifications/initialized")  # Out of order. No access to tools.
            assert send("tools/list", serial="early")["error"]["code"] == -32600
            assert send("initialize", {}, "bad")["error"]["code"] == -32602
            hello = send("initialize", dict(clientInfo=dict(name="wire", version="1"),
                                            capabilities={}, protocolVersion=version), 0)["result"]
            assert hello["protocolVersion"] == (version if version in VERSIONS else VERSIONS[-1])
            assert hello["serverInfo"]["name"] == "pyautogui" and hello["serverInfo"]["version"]
            assert hello["capabilities"]["tools"] == {"listChanged": False}
            assert not set(hello["capabilities"]) - {"experimental", "tools"}
            assert send("tools/list", serial="pending")["error"]["code"] == -32600
            send("notifications/initialized")
            yield send
            # Discovery, malformed calls and pings must never try to allocate a real desktop.
            assert not (Path(home) / ".local/state/agent-desktop").exists()
        finally:
            process.stdin.close()
            try:
                assert process.wait(timeout=5) == 0
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise


def pending(close_input):
    """A queued call, cancellation or blocked allocator cannot steal an acknowledgment."""
    from shutil import copy
    import time
    with TemporaryDirectory() as work:
        root = Path(work)
        (root / "bin").mkdir()
        (root / "mcp").mkdir()
        for file in ("server.py", "owndesk-mcp"):
            copy(SERVER.parent / file, root / "mcp")
        cli = root / "bin/agent-desktop"
        cli.write_text("""#!/bin/bash
[[ $1 == _env ]] || exit 1
exec >&- 2>&-
echo "$$" > "$HOME/started"
exec sleep 15
""")
        cli.chmod(0o700)
        env = dict(os.environ, HOME=work, T3CODE_THREAD_ID="blocked", OWNDESK_CALL_SECONDS="5")
        env.pop("AGENT_DESKTOP_ID", None)
        process = subprocess.Popen([sys.executable, "-Bu", root / "mcp/server.py"], env=env,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
        def recv(serial, code=None):
            assert select.select([process.stdout], [], [], 2)[0], "supervisor blocked"
            raw = process.stdout.readline()
            assert raw and raw.endswith(b"\n")
            response = json.loads(raw)
            assert response["id"] == serial and response["jsonrpc"] == "2.0", response
            if code:
                assert response["error"]["code"] == code
            else:
                assert "result" in response
        def frame(method, serial=None, **fields):
            msg = dict(method=method, params=fields, jsonrpc="2.0")
            if serial is not None:
                msg["id"] = serial
            return json.dumps(msg, ensure_ascii=False).encode() + b"\n"
        def call(serial):
            return frame("tools/call", serial, name="python", arguments={"code":"log('🔢')"})
        def cancel(serial):
            return frame("notifications/cancelled", requestId=serial)
        send = process.stdin.write
        pid = None
        try:
            hello = frame("initialize", 1, protocolVersion=VERSIONS[-1], capabilities={},
                          clientInfo={"name":"wire", "version":"1"})
            send(b"bad-json\n" + frame("ping", True) + hello + frame("notifications/initialized"))
            recv(None, -32700)
            recv(None, -32600)
            recv(1)
            data = call("first")
            cut = data.index("🔢".encode())+1
            send(data[:cut])
            send(data[cut:])
            start = root / "started"
            for _ in range(200):
                if start.exists() and start.stat().st_size:
                    break
                time.sleep(.01)
            pid = int(start.read_text())
            time.sleep(.1)
            send(call("first") + call(2) + call(2) + cancel(2) + frame("ping", "p"))
            recv("first", -32600)
            recv(2, -32600)
            recv(2, -32800)
            recv("p")
            send(cancel("first") + frame("ping", 2))
            recv("first", -32800)
            recv(2)
            assert not Path(f"/proc/{pid}").exists(), "cancelled launcher survived"
            start.unlink()
            send(call(3))
            for _ in range(200):
                if start.exists() and start.stat().st_size:
                    break
                time.sleep(.01)
            pid = int(start.read_text())
            # A reader that stopped draining output must not prevent orderly
            # shutdown or leave an in-flight launcher in its own process group.
            size = fcntl.fcntl(process.stdout.fileno(), fcntl.F_GETPIPE_SZ)
            send(frame("ping", "x" * (size * 2)))
            assert select.select([process.stdout], [], [], 1)[0], "no pending output"
            if close_input:
                process.stdin.close()
            else:
                process.terminate()
            assert process.wait(timeout=3) == 0
            assert not Path(f"/proc/{pid}").exists(), "launcher survived shutdown"
        finally:
            process.stdin.close()
            if process.poll() is None:
                if pid:
                    try:
                        with open(f"/proc/{pid}/stat") as status:
                            if int(status.read().split()[3]) == process.pid:
                                os.kill(pid, 9)
                    except ProcessLookupError:
                        pass
                    except FileNotFoundError:
                        pass
                process.stdout.close()
                process.wait(timeout=5)


if __name__ == "__main__":
    pending(close_input=True)
    pending(close_input=False)
    for version in (*VERSIONS, "2099-01-01"):
        with connect(version) as ask:
            ask("notifications/cancelled", {"requestId": "not-running"})
            assert ask("ping", serial="p")["result"] == {}
            tool, = ask("tools/list", {}, "discover")["result"]["tools"]
            assert tool["name"] == "python" and tool["inputSchema"] == {
                "type": "object", "properties": {"code": {"type": "string"}},
                "required": ["code"], "additionalProperties": False}
            for method in ("resources/list", "prompts/list"):
                assert ask(method, {}, method)["error"]["code"] == -32601
            for i, args in enumerate(({}, {"code": 1}, {"code": False},
                                      {"code": "pass", "extra": None}, {"code": None})):
                result = ask("tools/call", {"name": "python", "arguments": args}, i+100)["result"]
                assert result["isError"] and result["content"][0]["type"] == "text"
            bad = ask("tools/call", {"name": "unknown", "arguments": {}}, 1)["result"]
            assert bad["isError"] and "Unknown tool" in bad["content"][0]["text"]
            assert ask("ping", serial=0)["result"] == {}
    print("PASS stdio shutdown with a full pipe, negotiation, schema, pings, invalid calls and lazy allocation")
