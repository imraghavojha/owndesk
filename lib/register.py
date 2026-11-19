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
            send("config/value/write", {"keyPath": "mcp_servers.pyautogui", "mergeStrategy": "upsert",
                                        "value": setting}, 2)
        finally:
            process.stdin.close()


if sys.argv[1] == "codex":
    register_codex(dict(env_vars=["T3CODE_THREAD_ID"], omit_tools_from=["code_mode", "deferred"],
                        startup_timeout_sec=60, tool_timeout_sec=120))
else:
    release = Path(sys.argv[2])
    server = release / "mcp"
    env = ["--env", f"LD_LIBRARY_PATH={server}/.venv/lib"]
    command = ["--", str(server / ".venv/bin/python"), "-u", str(server / "server.py")]
    print(shlex.join(["codex", "mcp", "add", "pyautogui", *env, *command]))
    print("# Allow Codex to pass each session's thread ID to the server.")
    print(shlex.join(["python3", str(release / "lib/register.py"), "codex"]))
    print(shlex.join(["claude", "mcp", "add", "--scope", "user", "pyautogui", *env,
                      "--env", "T3CODE_THREAD_ID=${T3CODE_THREAD_ID}", *command]))
