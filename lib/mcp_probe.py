"""Internal stdio probe. Discovery never submits a tool call."""
import json
from pathlib import Path
import subprocess
import sys

CODE = """
import os
from pathlib import Path
key = os.environ['AGENT_DESKTOP_TOKEN']
assert f'/agent-desktop@{key}.service' in Path('/proc/self/cgroup').read_text()
assert os.environ['T3CODE_THREAD_ID'].startswith('owndesk-smoke-')
assert os.environ['DBUS_SESSION_BUS_ADDRESS'].startswith('unix:')
assert os.getcwd() == os.environ['OWNDESK_PROJECT_DIR']
assert tuple(pyautogui.size()) == (1280, 800)
log('private-ok')
"""


def exercise(command, *, smoke):
    # The parent bounds the whole exchange. Never display a raw MCP response.
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        def request(method, serial=None, **params):
            frame = dict(jsonrpc="2.0", method=method, params=params)
            if serial:
                frame["id"] = serial
            proc.stdin.write(json.dumps(frame).encode() + b"\n")
            proc.stdin.flush()
            if serial:
                reply = json.loads(proc.stdout.readline(65536))
                if reply.get("id") != serial:
                    raise ValueError("Unexpected response")
                return reply["result"]

        init = request("initialize", 1, protocolVersion="2025-06-18",
                       clientInfo={"name": "owndesk-probe", "version": "1"}, capabilities={})
        if "tools" not in init["capabilities"]:
            return False
        request("notifications/initialized")
        tools = request("tools/list", 2)["tools"]
        if [tool["name"] for tool in tools] != ["python"]:
            return False
        if smoke:
            result = request("tools/call", 3, name="python", arguments={"code": CODE})
            if result.get("isError") or not any(b.get("text", "").strip() == "private-ok" for b in result["content"]):
                return False
        proc.stdin.close()
        return proc.wait(timeout=5) == 0


if __name__ == "__main__":
    if sys.argv[1] == "discover":
        root = Path(sys.argv[2]) / "mcp"
        ok = exercise([root / ".venv/bin/python", "-IBu", root / "server.py"], smoke=False)
    elif sys.argv[1] == "smoke":
        ok = exercise([sys.argv[2], "mcp", "--cwd", sys.argv[3]], smoke=True)
    else:
        sys.exit(2)
    sys.exit(int(not ok))
