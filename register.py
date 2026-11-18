"""Print client registration commands or submit one setting to the Codex CLI."""

import json
from pathlib import Path
import shlex
import subprocess
import sys


def register_codex(setting):
    # mcp add supports static --env pairs. The app-server API also supports env_vars.
    with subprocess.Popen(["codex", "app-server", "--stdio"], text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        def send(method, params, serial=None):
            message = {"method": method, "params": params}
            if serial:
                message["id"] = serial
            print(json.dumps(message), file=process.stdin, flush=True)
            if serial:
                for line in process.stdout:
                    reply = json.loads(line)
                    if reply.get("id") == serial:
                        if "error" in reply:
                            sys.exit(reply["error"])
                        return
                sys.exit("Codex disconnected before acknowledging the setting.")

        try:
            send("initialize", {"clientInfo": {"name": "owndesk", "version": "1"}}, 1)
            send("initialized", {})
            send("config/value/write", {"keyPath": "mcp_servers.pyautogui", "mergeStrategy": "replace",
                                        "value": setting}, 2)
        finally:
            process.stdin.close()


if sys.argv[1] == "codex":
    register_codex(json.loads(sys.argv[2]))
else:
    release = Path(sys.argv[2])
    server = release / "d-pyautogui"
    spec = dict(command=str(server / ".venv/bin/python"), args=["-u", str(server / "server.py")],
                env={"LD_LIBRARY_PATH": str(server / ".venv/lib")})
    codex = dict(spec, env_vars=["T3CODE_THREAD_ID"], omit_tools_from=["code_mode", "deferred"],
                 startup_timeout_sec=60, tool_timeout_sec=120)
    print("# Codex uses codex app-server --stdio to persist the thread environment allowlist.")
    print(shlex.join(["python3", str(release / "register.py"), "codex", json.dumps(codex)]))
    spec["env"]["T3CODE_THREAD_ID"] = "${T3CODE_THREAD_ID}"
    print("claude mcp remove --scope user pyautogui 2>/dev/null || true")
    print(shlex.join(["claude", "mcp", "add-json", "--scope", "user", "pyautogui",
                      json.dumps(dict(type="stdio", **spec))]))
