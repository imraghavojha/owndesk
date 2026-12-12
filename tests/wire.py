"""Exercise the public stdio protocol without reusing the production decoder or server objects."""
from contextlib import contextmanager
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
            hello = send("initialize", dict(clientInfo=dict(name="wire", version="1"),
                                            capabilities={}, protocolVersion=version), 0)["result"]
            assert hello["protocolVersion"] == (version if version in VERSIONS else VERSIONS[-1])
            assert hello["serverInfo"]["name"] == "pyautogui" and hello["serverInfo"]["version"]
            assert hello["capabilities"]["tools"] == {"listChanged": False}
            assert not set(hello["capabilities"]) - {"experimental", "tools"}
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


if __name__ == "__main__":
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
    print("PASS stdio negotiation, schema, pings, invalid calls and lazy allocation")
