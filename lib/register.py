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


def print_register(release, clients):
    # Rollback can select a pre-manifest release with no "mcp" verb.
    marker = release / ".complete"
    if marker.is_file() and not marker.stat().st_size and not (release / "lib/launch.py").is_file():
        if clients:
            print("# Legacy release. Launch the client from the new checkout with ./bin/agent-desktop scope --new.")
        command = ["--", str(release / "mcp/.venv/bin/python"), "-u", str(release / "mcp/server.py")]
    else:
        command = ["--", str(release / "bin/agent-desktop"), "mcp"]
    if "codex" in clients:
        print(shlex.join(["codex", "mcp", "add", "pyautogui", *command]))
        print("# Allow Codex to pass each session's thread ID to the server.")
        print(shlex.join(["python3", str(release / "lib/register.py"), "codex"]))
    if "claude" in clients:
        print(shlex.join(["claude", "mcp", "add", "--scope", "user", "pyautogui",
                          "--env", "T3CODE_THREAD_ID=${T3CODE_THREAD_ID}", *command]))
    if "opencode" in clients:
        print("# Merge into ~/.config/opencode/opencode.jsonc. Then start OpenCode with")
        print(f"# {release / 'bin/owndesk-opencode'}, or set that as the OpenCode binary in T3 Code.")
        print(json.dumps({"mcp": {"pyautogui": {"type": "local", "command": command[1:],
                                                "enabled": True, "timeout": 120000}}}))


if __name__ == "__main__":
    if sys.argv[1] == "codex":
        register_codex(dict(env_vars=["T3CODE_THREAD_ID"], omit_tools_from=["code_mode", "deferred"],
                            startup_timeout_sec=60, tool_timeout_sec=120))
    else:
        print_register(Path(sys.argv[2]), ("codex", "claude", "opencode"))
