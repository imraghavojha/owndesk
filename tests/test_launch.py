"""Exercise literal execution, nested sessions and the user-manager boundary."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import launch
import desktop
from desktop import ready


class Launch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.project = self.home / "space ;$(touch WRONG) ' $USER"
        self.project.mkdir()
        (self.home / "bin").mkdir()
        lib = self.home / "lib"
        lib.mkdir()
        self.cli = self.home / "bin/agent-desktop"
        shutil.copy(ROOT / "bin/agent-desktop", self.cli)
        for name in ("common.sh", "launch.py"):
            shutil.copy(ROOT / "lib" / name, lib)
        with (lib / "common.sh").open("a") as f:
            f.write("""
manager_runtime=$HOME
userctl() {
    [[ $1 == show ]] || return 1
    case ${!#} in
        agent-desktop-handoff@*) [[ -f $HOME/taken ]] && echo active || echo inactive ;;
        *) printf 'ActiveState=active\\nJob=\\n' ;;
    esac
}
""")
        # Redirect only the test X socket path. Use a real temporary D-Bus.
        (lib / "desktop.py").write_text(
            f"import sys, pathlib\nsys.path.insert(0, {str(ROOT / 'lib')!r})\n"
            "from desktop import shell_display\np = pathlib.Path(sys.argv[1])\n"
            "sys.exit(shell_display(p, p))\n")
        self.bus = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address=1"],
                                    stdout=subprocess.PIPE, text=True)
        self.addCleanup(self.bus.stdout.close)
        self.addCleanup(self.bus.wait, 4)
        self.addCleanup(self.bus.terminate)
        self.addr = self.bus.stdout.readline().strip()
        self.env = dict(HOME=str(self.home), PATH=os.environ["PATH"], T3CODE_THREAD_ID="outer",
                        CODEX_THREAD_ID="inner", CLAUDE_CODE_SESSION_ID="third",
                        WAYLAND_DISPLAY="unrelated", DISPLAY="localhost:10",
                        DBUS_SESSION_BUS_ADDRESS="unix:path=/unrelated")
        self.sockets = {}
        self.inner = self.session("inner", 21)
        self.outer = self.session("outer", 22)

    def session(self, key, number):
        token = hashlib.sha256(key.encode()).hexdigest()[:12]
        runtime = self.home / f"agent-desktop-{token}"
        runtime.mkdir(mode=0o700)
        state = self.home / ".local/state/agent-desktop" / token
        state.mkdir(parents=True)
        (state / "thread-id").write_text(key + "\n")
        (runtime / "display").write_text(f":{number}\n{self.addr}\n")
        (runtime / "lease").touch()
        (runtime / "Xauthority").write_text("synthetic")
        for name in ("apps.sock", f"X{number}"):
            listener = socket.socket(socket.AF_UNIX)
            self.addCleanup(listener.close)
            self.sockets[runtime / name] = listener
            listener.bind(str(runtime / name))
            listener.listen()
        return runtime

    def cli_run(self, *args, env=None, ok=True):
        result = subprocess.run([self.cli, "shell", *args], env=env or self.env,
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result

    def test_nested_project_and_args(self):
        argv = ["$(touch WRONG)", "$HOME", "x;false", "a\nb", "-n"]
        result = self.cli_run("--cwd", self.project, "--", self.cli, "shell", "--agent", "codex", "--",
                              self.cli, "shell", "--", "python3", "-ISc",
                              "import os,sys,json; print(json.dumps([os.getcwd(),sys.argv[1:],dict(os.environ)]))",
                              *argv)
        cwd, actual, env = json.loads(result.stdout)
        self.assertEqual((cwd, actual), (str(self.project), argv))
        self.assertFalse((self.project / "WRONG").exists())
        self.assertEqual(env["DISPLAY"], ":21")
        self.assertEqual(env["T3CODE_THREAD_ID"], env["AGENT_DESKTOP_ID"])
        self.assertEqual(env["T3CODE_THREAD_ID"], "inner")
        self.assertEqual(env["DBUS_SESSION_BUS_ADDRESS"], self.addr)
        self.assertEqual(env["XAUTHORITY"], str(self.inner / "Xauthority"))
        self.assertNotIn("WAYLAND_DISPLAY", env)
        self.assertNotIn(str(self.outer), json.dumps(env))
        self.assertFalse(any(key.startswith("AGENT_DESKTOP_EXPECTED_") for key in env))

    def test_no_new_or_linked_state_on_attachment(self):
        state = self.home / ".local/state/agent-desktop"
        before = set(state.iterdir())
        self.cli_run("--id", "unused", "--", "true", ok=False)
        self.assertEqual(set(state.iterdir()), before)
        (state / self.inner.name[-12:] / "input.lock").symlink_to(self.project / "WRONG")
        self.cli_run("--agent", "codex", "--", "true", ok=False)
        self.assertFalse((self.project / "WRONG").exists())

    def test_fresh_client_discards_stale_agent_ids(self):
        with patch.dict(os.environ, self.env, clear=True), patch.object(launch, "delegated", return_value=True), \
                patch.object(os, "execvpe") as execute:
            launch.main("scope", ["--new", "--", "client"])
        _, _, env = execute.call_args.args
        self.assertNotIn("CLAUDE_CODE_SESSION_ID", env)
        self.assertNotIn("CODEX_THREAD_ID", env)
        self.assertNotEqual(env["T3CODE_THREAD_ID"], "outer")

    def test_stale_incomplete_and_takeover(self):
        for extra in (dict(AGENT_DESKTOP_ID="wrong"), dict(T3CODE_THREAD_ID="owndesk-login"),
                      dict(T3CODE_THREAD_ID="$SECRET"), dict(AGENT_DESKTOP_TOKEN="other"),
                      dict(AGENT_DESKTOP_TOKEN=self.outer.name[-12:], AGENT_DESKTOP_LEASE_ID="9:0")):
            self.cli_run("--", "true", env=dict(self.env, **extra), ok=False)
        self.cli_run("--cwd", self.home / "missing", "--", "true", ok=False)
        (self.home / "taken").touch()
        self.assertEqual(self.cli_run("--", "true", ok=False).returncode, 3)
        (self.home / "taken").unlink()
        self.assertTrue(ready(self.outer, self.outer))
        (self.outer / "display").write_text(":22\nunix:path=/run/user/1000/bus\n")
        self.cli_run("--", "true", ok=False)
        (self.outer / "display").unlink()
        (self.outer / "display").symlink_to(self.inner / "display")
        self.cli_run("--", "true", ok=False)

    def test_dead_socket_and_changed_reservation(self):
        reservation = self.inner / "display-reservation"
        reservation.write_text(":99\n")
        self.assertFalse(ready(self.inner, self.inner))
        reservation.write_text(":21\n")
        self.assertTrue(ready(self.inner, self.inner))
        endpoint = self.inner / "apps.sock"
        self.sockets[endpoint].close()
        self.assertTrue(endpoint.is_socket())
        self.assertFalse(ready(self.inner, self.inner))
        self.cli_run("--agent", "codex", "--", "true", ok=False)

    def test_display_changed_while_checking_sockets(self):
        display = self.outer / "display"
        def restart(_paths):
            display.rename(display.with_name("old"))
            display.write_text(f":21\n{self.addr}\n")
            return True
        with patch.object(desktop, "listening", side_effect=restart):
            self.assertFalse(ready(self.outer, self.outer))

    def test_fifo_or_link_swapped_after_stat(self):
        display = self.outer / "display"
        original = desktop.owned
        def switch(path):
            info = original(path)
            path.rename(path.with_name("stale"))
            os.mkfifo(path)
            return info
        with patch.object(desktop, "owned", side_effect=switch), self.assertRaises(ValueError):
            desktop.metadata(display, 256)
        self.cli_run("--", "true", ok=False)

    def test_scope_from_ssh(self):
        with patch.dict(os.environ, dict(self.env, PRIVATE_CANARY="not-forwarded"), clear=True), \
                patch.object(launch, "delegated", return_value=False), \
                patch.object(os, "execvpe") as execute:
            launch.main("scope", ["--agent", "claude", "--", "client", "${LITERAL}"])
        exe, cmd, env = execute.call_args.args
        self.assertEqual(exe, "systemd-run")
        for flag in ("--user", "--wait", "--pipe", "--same-dir", "--quiet", "--expand-environment=no"):
            self.assertIn(flag, cmd)
        self.assertNotIn("--scope", cmd)
        self.assertEqual(cmd[-2:], ["client", "${LITERAL}"])
        self.assertEqual(env["T3CODE_THREAD_ID"], "third")
        self.assertNotIn("DISPLAY", env)
        self.assertNotIn("PRIVATE_CANARY", " ".join(cmd))
        self.assertEqual(env["DBUS_SESSION_BUS_ADDRESS"], f"unix:path={launch.RUNTIME}/bus")

    def test_delegated_mcp(self):
        with patch.dict(os.environ, self.env, clear=True), patch.object(launch, "delegated", return_value=True), \
                patch.object(os, "execve") as execute:
            launch.main("mcp", [])
        binary, cmd, env = execute.call_args.args
        self.assertEqual(binary, str(ROOT / "mcp/owndesk-mcp"))
        self.assertEqual(cmd[1], str(ROOT / "mcp/.venv/bin/python"))
        self.assertEqual((Path(cmd[2]) / "thread-id").read_text(), "outer\n")
        self.assertEqual(env["OWNDESK_PROJECT_DIR"], os.getcwd())
        self.assertNotIn("DISPLAY", env)


if __name__ == "__main__":
    unittest.main()
