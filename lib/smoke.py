"""Run one unseeded synthetic desktop and a real stdio tool call, then retire only that session."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
from host import DEFAULT_PREFIX, ROOT, RUNTIME, Report, config_home, ctl, run
from launch import clean
from prune import has_mount
from releases import Unsafe, allocation, check_prefix, locked, selector, verify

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


def exercise(cli, cwd):
    # Parent owns a deadline over the entire exchange. Never display a raw MCP response.
    with subprocess.Popen([cli, "mcp", "--cwd", cwd], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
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

        request("initialize", 1, protocolVersion="2025-06-18",
                clientInfo={"name": "owndesk-smoke", "version": "1"}, capabilities={})
        request("notifications/initialized")
        tools = request("tools/list", 2)["tools"]
        if [tool["name"] for tool in tools] != ["python"]:
            return False
        result = request("tools/call", 3, name="python", arguments={"code": CODE})
        proc.stdin.close()
        return (proc.wait(timeout=5) == 0 and not result.get("isError") and
                any(block.get("text", "").strip() == "private-ok" for block in result["content"]))


class Synthetic:
    def __init__(self, home, runtime):
        self.key = "owndesk-smoke-" + uuid.uuid4().hex
        self.token = sha256(self.key.encode()).hexdigest()[:12]
        self.runtime = runtime
        self.folder = runtime / f"agent-desktop-{self.token}"
        self.state = home / ".local/state/agent-desktop" / self.token
        self.data = home / ".local/share/agent-desktop" / self.token
        self.downloads = home / "Downloads/owndesk" / self.token
        self.created = {}
        self.env = dict(os.environ)
        clean(self.env)
        self.env.update(T3CODE_THREAD_ID=self.key, AGENT_DESKTOP_ID=self.key)

    def stopped(self):
        result = ctl("show", "-p", "ActiveState,Job", f"agent-desktop@{self.token}.service", runtime=self.runtime)
        lines = result.out.splitlines()
        return (not result.code and "Job=" in lines and
                ("ActiveState=inactive" in lines or "ActiveState=failed" in lines)
                and not os.path.lexists(self.folder))

    def reserve(self):
        with allocation(self.runtime):
            if not self.stopped() or os.path.lexists(f"/tmp/owndesk-{self.token}"):
                raise Unsafe("Already in use.")
            for path in (self.state, self.data, self.downloads):
                if path.parent.is_symlink() or os.path.lexists(path):
                    raise Unsafe("Existing or linked path.")
            for path in (self.state, self.data, self.downloads):
                path.mkdir(mode=0o700, parents=True)
                self.created[path] = path.lstat()
            # A pre-existing empty Chrome directory also blocks seeding on older services.
            (self.data / "chrome").mkdir(mode=0o700)
            (self.state / "thread-id").write_text(self.key + "\n")

    def cleanup(self, cli, attempted):
        if attempted and run([cli, "stop"], env=self.env, timeout=35).code:
            return False
        if self.created:
            with allocation(self.runtime):
                if (not self.stopped() or any(not os.path.samestat(info, path.lstat()) or has_mount(path)
                                              for path, info in self.created.items())):
                    return False
                if attempted and (self.state / "thread-id").read_text() != self.key + "\n":
                    return False
                for path in self.created:
                    shutil.rmtree(path)
        return True

    def run(self, cli, report):
        attempted = False
        try:
            self.reserve()
            attempted = True
            result = run([cli, "start"], env=self.env, timeout=60)
            report.check("smoke.desktop", not result.code,
                         "Check free capacity and desktop startup. Smoke never evicts existing desktops.")
            if not result.code:
                result = run(["/usr/bin/python3", "-IBS", Path(__file__).resolve(), "_probe", cli, self.state],
                             env=self.env, timeout=75)
                report.check("smoke.mcp", not result.code,
                             "Check scope launch, private display, cgroup, runtime and MCP registration.")
        except (OSError, Unsafe, KeyboardInterrupt):
            report.check("smoke.reserve", False, "Check user manager and synthetic workspace availability.")
        finally:
            try:
                removed = self.cleanup(cli, attempted)
            except (OSError, Unsafe):
                removed = False
            report.check("smoke.cleanup", removed, "Inspect only the residual owndesk-smoke session locally.")


def interrupted(_signal, _frame):
    raise InterruptedError


def main():
    parser = argparse.ArgumentParser(prog="agent-desktop smoke", description=__doc__)
    parser.add_argument("--json", action="store_true")
    default = ROOT.parent if (ROOT / ".complete").is_file() else DEFAULT_PREFIX
    parser.add_argument("--prefix", type=Path, default=default)
    args = parser.parse_args()
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    report = Report("smoke")
    try:
        prefix = check_prefix(args.prefix)
        with locked(prefix, shared=True):
            release = selector(prefix, "current", required=True)
            verify(release)
            unit = "agent-desktop@.service"
            if not (config_home() / "systemd/user" / unit).samefile(release / "systemd" / unit):
                raise Unsafe("Mismatched service.")
            Synthetic(Path.home(), RUNTIME).run(release / "bin/agent-desktop", report)
    except (OSError, Unsafe, RuntimeError):
        report.check("smoke.install", False, "Verify the linked installation and user manager before smoke.")
    return report.emit(args.json)


if __name__ == "__main__":
    if sys.argv[1:2] == ["_probe"]:
        sys.exit(int(not exercise(*sys.argv[2:])))
    sys.exit(main())
